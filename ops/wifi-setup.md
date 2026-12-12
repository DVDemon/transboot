# Журнал работ: настройка WiFi (сеть MTS) и отказ от Ethernet

**Дата:** 12.12.2026 · **Хост:** `Transbot` · **Исполнитель:** агент DSH

## Задача

Подключить робота к WiFi-сети **MTS** (SSID `MTS`, WPA2) так, чтобы можно было отключить Ethernet-кабель
и управлять роботом по сети.

## Исходная топология (важное уточнение)

На плате **два** WiFi-адаптера, и изначально я ошибочно определил их принадлежность (перепутал порядок вывода
`ethtool -i`). Фактически:

| Интерфейс | Устройство | MAC | Что висело |
|---|---|---|---|
| **`wlan0`** | **Intel Wireless 8265/8275**, PCIe `0000:01:00.0`, драйвер `iwlwifi` | `14:75:5b:0c:6b:01` | хотспот **«Transbot»** (`192.168.1.11/24`, `ipv4.method shared`, dnsmasq-DHCP) |
| **`wlan1`** | USB-донгл **Realtek RTL8822BU** (`2357:012d`, `rtl88x2bu`) | `6c:4c:bc:77:f3:a6` | пусто |

Во время работ **донгл был физически изъят** → `wlan1` исчез, и вся нагрузка легла на Intel-карту.
Поэтому MTS поднят на `wlan0`, а хотспот отдан донглу (профиль ждёт его возврата).

## Что настроено

### 1. Профиль MTS

```bash
sudo nmcli connection add type wifi ifname wlan0 con-name "MTS" ssid "MTS"
sudo nmcli connection modify MTS wifi-sec.key-mgmt wpa-psk wifi-sec.psk "<пароль>"
sudo nmcli connection modify MTS connection.autoconnect yes connection.autoconnect-priority 10
sudo nmcli connection modify MTS connection.autoconnect-retries -1
sudo nmcli connection modify MTS ipv4.method auto ipv6.method ignore
sudo nmcli connection modify MTS 802-11-wireless.powersave 2   # отключить энергосбережение
sudo nmcli connection modify MTS 802-11-wireless.mac-address 14:75:5B:0C:6B:01  # привязка к Intel-карте
```

Пароль хранится в `/etc/NetworkManager/system-connections/MTS` (права 600, только root).

### 2. Привязка профилей по MAC

Имена `wlan0`/`wlan1` назначаются по порядку регистрации устройств, поэтому профили привязаны к **MAC-адресам**:

| Профиль | MAC | Роль |
|---|---|---|
| `MTS` | `14:75:5B:0C:6B:01` (Intel) | клиент, autoconnect, приоритет 10 |
| `Wi-Fi connection 1` | `6C:4C:BC:77:F3:A6` (донгл) | хотспот `Transbot`, autoconnect, приоритет 1 |

Так при возврате донгла MTS останется на Intel-карте, а AP поднимется на донгле.

### 3. Хотспот переведён в отдельную подсеть

Было `192.168.1.11/24` и `ipv4.gateway 192.168.1.1` — та же подсеть, что eth0 и MTS. После отключения кабеля
маршрут к шлюзу `192.168.1.1` уходил бы в AP-интерфейс, и связь по WiFi ломалась. Изменено:

```bash
sudo nmcli connection modify "Wi-Fi connection 1" ipv4.addresses 192.168.4.1/24
sudo nmcli connection modify "Wi-Fi connection 1" ipv4.gateway ""
```

Теперь у хотспота своя подсеть `192.168.4.0/24`, клиенты получают `192.168.4.x`, робот — `192.168.4.1`.

### 4. Исправлен выбор `ROS_IP` в `~/.bashrc`

Старая логика: `eth0` → `wlan0` (а `wlan0` теперь WiFi-клиент, но раньше был AP) → `lo`. При отключении кабеля
`ROS_MASTER_URI` указывал бы на адрес точки доступа. Новая логика — **IP активного аплинка**:

```bash
ip=$(ip route get 8.8.8.8 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}')
[ -z "$ip" ] && ip=$(ip -4 -o addr show eth0  2>/dev/null | awk '{print $4}' | cut -d/ -f1)
[ -z "$ip" ] && ip=$(ip -4 -o addr show wlan1 2>/dev/null | awk '{print $4}' | cut -d/ -f1)
[ -z "$ip" ] && ip=$(ip -4 -o addr show wlan0 2>/dev/null | awk '{print $4}' | cut -d/ -f1)
[ -z "$ip" ] && ip=127.0.0.1
```

Бэкап: `ops/bashrc.bak` и `~/.bashrc.bak.20261212`.

## Результат

```
wlan0  Intel 8265 → MTS, 5 ГГц ch44, -43 dBm, 866 Мбит/с
       IP 192.168.1.93/24, gw 192.168.1.1, DNS 192.168.1.1
eth0   192.168.1.92/24 (кабель пока подключён)
```

| Проверка | Результат |
|---|---|
| Интернет/DNS через WiFi | OK (`curl --interface 192.168.1.93`) |
| Flask `:6500` на `192.168.1.93` | HTTP 200 |
| `web_video_server` `:8080` | HTTP 200 |
| mDNS | `Transbot.local → 192.168.1.93` (avahi активен) |
| SSH | демон отвечает на `192.168.1.93:22` |
| Failover `ROS_IP` | без eth0: `ROS_IP=192.168.1.93`, `http://192.168.1.93:11311` |

## Что делать, чтобы убрать кабель

1. Отключить Ethernet.
2. Робот остаётся доступен по **`192.168.1.93`** (или **`transbot.local`**).
3. **Важно:** запущенный ROS-стек стартовал с `ROS_IP=192.168.1.92` и продолжает рекламировать этот адрес.
   Чтобы узлы и `ROS_MASTER_URI` переехали на WiFi, нужно перезапустить стек:

   ```bash
   sudo reboot        # после ребута стек поднимется уже с 192.168.1.93
   ```

   Либо, не перезагружаясь, перезапустить приложение и поднять стек заново.

Весь стек после ребута поднимается сам (проверено): автологин `jetson` → `~/.config/autostart/bash.desktop`
→ `start_transbot.sh` → `transbot_main.pyc` → `roslaunch transbot_program`.

## Замечания

* **Хотспот «Transbot»** сейчас не работает: донгл изъят. При подключении донгла профиль поднимется сам
  (привязка по MAC), робот будет доступен как `192.168.4.1` для клиентов AP.
* **Адрес по DHCP**: `192.168.1.93` выдан роутером MTS. Для гарантии стабильности лучше сделать
  reservation по MAC `14:75:5B:0C:6B:01` в роутере; альтернатива — обращаться по `transbot.local`.
* Intel-карта работает в 5 ГГц диапазоне (канал 44, 80 МГц) — для видео и телеметрии предпочтительнее 2.4 ГГц.
  При ухудшении сигнала профиль можно переключить на 2.4 ГГц (`802-11-wireless.band bg`).
* Энергосбережение на WiFi отключено (`powersave 2`) — меньше риск «залипаний» при потоковом видео.
* `ipv6.method ignore` — IPv6 намеренно выключен, чтобы не тянуть лишние маршруты.
