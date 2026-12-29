"""Hằng số dùng chung."""

DOMAIN = "smart_dehumidifier"

CONF_SWITCH = "switch"
CONF_HUMIDITY = "humidity_sensor"
CONF_TEMPERATURE = "temperature_sensor"
CONF_POWER = "power_sensor"
CONF_ON_LEVEL = "on_level"
CONF_OFF_LEVEL = "off_level"
CONF_OFFSET = "humidity_offset"
CONF_FULL_WATTS = "full_watts"
CONF_FULL_DELAY = "full_delay"
CONF_MIN_CYCLE = "min_cycle"
CONF_SENSOR_TIMEOUT = "sensor_timeout"

DEFAULTS = {
    CONF_ON_LEVEL: 75,
    CONF_OFF_LEVEL: 65,
    CONF_OFFSET: 0,  # cộng vào số của cảm biến phòng
    CONF_FULL_WATTS: 5,
    CONF_FULL_DELAY: 60,  # giây
    CONF_MIN_CYCLE: 5,  # phút
    CONF_SENSOR_TIMEOUT: 4,  # giờ
}

MIN_LEVEL = 30
MAX_LEVEL = 95
MAX_OFFSET = 20
MIN_GAP = 2  # mức bật phải cao hơn mức tắt ít nhất chừng này
