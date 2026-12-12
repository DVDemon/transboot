"""Оценка уровня заряда батареи по напряжению.

Платформа отдаёт только напряжение (`transbot_msgs/Battery` = одно поле Voltage),
процент заряда микроконтроллер не публикует. Поэтому уровень считается по
типовой разрядной кривой батареи 3S (11.1 В номинал, 12.6 В полный заряд).

Точность — ориентировочная (±10%): кривая зависит от нагрузки, температуры и
типа элементов (Li-ion 18650 или LiPo). Под нагрузкой напряжение проседает,
поэтому сразу после разгона процент будет занижен.
"""

# точки разрядной кривой 3S: (напряжение, процент)
CURVE = [
    (12.60, 100),
    (12.30, 90),
    (12.00, 75),
    (11.80, 60),
    (11.60, 45),
    (11.40, 30),
    (11.20, 18),
    (11.00, 8),
    (10.60, 0),
]

# ниже этого порога ехать уже рискованно
LOW_THRESHOLD_PERCENT = 20


def voltage_to_percent(voltage):
    """Линейная интерполяция по точкам кривой, зажатая в 0…100."""
    if voltage is None:
        return None
    try:
        voltage = float(voltage)
    except (TypeError, ValueError):
        return None
    if voltage != voltage:          # NaN
        return None

    if voltage >= CURVE[0][0]:
        return 100
    if voltage <= CURVE[-1][0]:
        return 0

    for (v_high, p_high), (v_low, p_low) in zip(CURVE, CURVE[1:]):
        if v_low <= voltage <= v_high:
            span = v_high - v_low
            ratio = (voltage - v_low) / span if span else 0.0
            return int(round(p_low + (p_high - p_low) * ratio))
    return None


def describe(voltage):
    percent = voltage_to_percent(voltage)
    if percent is None:
        return {'voltage': None, 'percent': None, 'low': False}
    return {
        'voltage': round(float(voltage), 2),
        'percent': percent,
        'low': percent <= LOW_THRESHOLD_PERCENT,
        'estimate': True,
    }
