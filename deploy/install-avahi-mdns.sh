#!/bin/bash
# Исключает виртуальные интерфейсы из mDNS, чтобы Transbot.local указывал на LAN-адрес.
set -e
CONF=/etc/avahi/avahi-daemon.conf
LINE='deny-interfaces=docker0,l4tbr0,rndis0,usb0,dummy0'

sudo cp "$CONF" "$CONF.bak.$(date +%Y%m%d)"
if grep -q '^deny-interfaces=' "$CONF"; then
    sudo sed -i "s|^deny-interfaces=.*|$LINE|" "$CONF"
else
    sudo sed -i "s|^#deny-interfaces=.*|$LINE|" "$CONF"
fi
sudo systemctl restart avahi-daemon
sleep 2
avahi-resolve -n "$(hostname).local"
