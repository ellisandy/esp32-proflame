import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import (
    binary_sensor,
    spi,
    switch,
    number,
    button,
    light,
    sensor,
    text_sensor,
)
from esphome.const import (
    CONF_ID,
    CONF_CS_PIN,
    CONF_OUTPUT_ID,
    ENTITY_CATEGORY_CONFIG,
    DEVICE_CLASS_PROBLEM,
    ENTITY_CATEGORY_DIAGNOSTIC,
    STATE_CLASS_TOTAL_INCREASING,
    STATE_CLASS_MEASUREMENT,
    UNIT_MINUTE,
)
from esphome import pins

DEPENDENCIES = ["spi"]
AUTO_LOAD = [
    "binary_sensor", "switch", "number", "button", "light", "sensor", "text_sensor"
]

proflame2_ns = cg.esphome_ns.namespace("proflame2")
ProFlame2Component = proflame2_ns.class_(
    "ProFlame2Component", cg.Component, spi.SPIDevice
)

# Switch types
ProFlame2PowerSwitch = proflame2_ns.class_(
    "ProFlame2PowerSwitch", switch.Switch, cg.Component
)
ProFlame2PilotSwitch = proflame2_ns.class_(
    "ProFlame2PilotSwitch", switch.Switch, cg.Component
)
ProFlame2AuxSwitch = proflame2_ns.class_(
    "ProFlame2AuxSwitch", switch.Switch, cg.Component
)
ProFlame2SecondaryFlameSwitch = proflame2_ns.class_(
    "ProFlame2SecondaryFlameSwitch", switch.Switch, cg.Component
)

# Number types (flame + fan; light migrated to a Light entity below)
ProFlame2FlameNumber = proflame2_ns.class_(
    "ProFlame2FlameNumber", number.Number, cg.Component
)
ProFlame2FanNumber = proflame2_ns.class_(
    "ProFlame2FanNumber", number.Number, cg.Component
)

# Light (replaces former ProFlame2LightNumber so HA exposes it as a HomeKit Light)
ProFlame2Light = proflame2_ns.class_("ProFlame2Light", light.LightOutput)

# esp32-proflame additions
ProFlame2RuntimeLimitNumber = proflame2_ns.class_(
    "ProFlame2RuntimeLimitNumber", number.Number, cg.Component
)
ProFlame2ExtendButton = proflame2_ns.class_(
    "ProFlame2ExtendButton", button.Button, cg.Component
)
ProFlame2EmergencyOffButton = proflame2_ns.class_(
    "ProFlame2EmergencyOffButton", button.Button, cg.Component
)
CONF_RUNTIME_LIMIT = "runtime_limit"
CONF_RUNTIME_LIMIT_NUMBER = "runtime_limit_number"
CONF_REMAINING_RUNTIME = "remaining_runtime"
CONF_LAST_OFF_REASON = "last_off_reason"
# esp32-proflame: monitoring signals.
CONF_RADIO_PROBLEM = "radio_problem"
CONF_RUNTIME_LIMIT_CUTOFFS = "runtime_limit_cutoffs"
CONF_EXTEND = "extend"
CONF_EMERGENCY_OFF = "emergency_off"
CONF_DEFAULTS = "defaults"

def _runtime_limit(value):
    if isinstance(value, str) and value.lower() in ("none", "off"):
        return 0
    return cv.positive_time_period_seconds(value).total_seconds

DEFAULTS_SCHEMA = cv.Schema(
    {
        cv.Optional("flame", default=6): cv.int_range(min=0, max=6),
        cv.Optional("fan", default=2): cv.int_range(min=0, max=6),
        cv.Optional("light", default=0): cv.int_range(min=0, max=6),
        cv.Optional("secondary_flame", default=True): cv.boolean,
        cv.Optional("aux", default=False): cv.boolean,
        cv.Optional("pilot", default="ipi"): cv.one_of("ipi", "cpi", lower=True),
    }
)

ProFlame2PairButton = proflame2_ns.class_(
    "ProFlame2PairButton", button.Button, cg.Component
)
ProFlame2PairConfirmButton = proflame2_ns.class_(
    "ProFlame2PairConfirmButton", button.Button, cg.Component
)
ProFlame2PairCancelButton = proflame2_ns.class_(
    "ProFlame2PairCancelButton", button.Button, cg.Component
)

CONF_GDO0_PIN = "gdo0_pin"
# T-Embed CC1101 board-quirk pins. Optional everywhere; ignored on plain
# ESP32 + breakout hardware. See proflame2_cc1101.h for semantics.
CONF_PWR_EN_PIN = "pwr_en_pin"
CONF_ANT_SW0_PIN = "ant_sw0_pin"
CONF_ANT_SW1_PIN = "ant_sw1_pin"
CONF_SERIAL_NUMBER = "serial_number"
CONF_POWER = "power"
CONF_PILOT = "pilot"
CONF_AUX = "aux"
CONF_SECONDARY_FLAME = "secondary_flame"
CONF_FLAME = "flame"
CONF_FAN = "fan"
CONF_LIGHT = "light"
CONF_PAIR = "pair"
CONF_PAIR_CONFIRM = "pair_confirm"
CONF_PAIR_CANCEL = "pair_cancel"
CONF_ECC_CONSTANTS = "ecc_constants"
CONF_ECC_C1 = "c1"
CONF_ECC_D1 = "d1"
CONF_ECC_C2 = "c2"
CONF_ECC_D2 = "d2"

# Read-only diagnostic text-sensor exports of the active pairing identity.
# All three are populated once at setup() (after NVS load) and re-published
# whenever learn-mode commits a new candidate.
CONF_SERIAL_NUMBER_SENSOR = "serial_number_sensor"
CONF_ECC_CONSTANTS_SENSOR = "ecc_constants_sensor"
CONF_PAIRING_SOURCE_SENSOR = "pairing_source_sensor"

# Defaults match the dangerouslaser pairing (serial 0x320A02). Other
# fireplaces will need different values — see README "Pairing your remote".
ECC_DEFAULTS = {
    CONF_ECC_C1: 0x08,
    CONF_ECC_D1: 0x0E,
    CONF_ECC_C2: 0x0B,
    CONF_ECC_D2: 0x07,
}

ECC_SCHEMA = cv.Schema(
    {
        cv.Optional(CONF_ECC_C1, default=ECC_DEFAULTS[CONF_ECC_C1]): cv.hex_int_range(
            min=0, max=0xF
        ),
        cv.Optional(CONF_ECC_D1, default=ECC_DEFAULTS[CONF_ECC_D1]): cv.hex_int_range(
            min=0, max=0xF
        ),
        cv.Optional(CONF_ECC_C2, default=ECC_DEFAULTS[CONF_ECC_C2]): cv.hex_int_range(
            min=0, max=0xF
        ),
        cv.Optional(CONF_ECC_D2, default=ECC_DEFAULTS[CONF_ECC_D2]): cv.hex_int_range(
            min=0, max=0xF
        ),
    }
)

LIGHT_SCHEMA = light.light_schema(ProFlame2Light, light.LightType.BRIGHTNESS_ONLY)

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(ProFlame2Component),
        cv.Required(CONF_CS_PIN): pins.gpio_output_pin_schema,
        cv.Optional(CONF_GDO0_PIN): pins.gpio_input_pin_schema,
        cv.Optional(CONF_PWR_EN_PIN): pins.gpio_output_pin_schema,
        cv.Optional(CONF_ANT_SW0_PIN): pins.gpio_output_pin_schema,
        cv.Optional(CONF_ANT_SW1_PIN): pins.gpio_output_pin_schema,
        # esp32-proflame: no default identity. Without a serial here or a
        # learned pairing the component refuses to transmit.
        cv.Optional(CONF_SERIAL_NUMBER): cv.hex_uint32_t,
        cv.Optional(CONF_RUNTIME_LIMIT, default="12h"): _runtime_limit,
        cv.Optional(CONF_DEFAULTS, default={}): DEFAULTS_SCHEMA,
        cv.Optional(CONF_RUNTIME_LIMIT_NUMBER): number.number_schema(
            ProFlame2RuntimeLimitNumber,
            entity_category=ENTITY_CATEGORY_CONFIG,
            icon="mdi:timer-cog-outline",
        ),
        cv.Optional(CONF_REMAINING_RUNTIME): sensor.sensor_schema(
            unit_of_measurement=UNIT_MINUTE,
            accuracy_decimals=0,
            state_class=STATE_CLASS_MEASUREMENT,
            icon="mdi:timer-sand",
        ),
        cv.Optional(CONF_LAST_OFF_REASON): text_sensor.text_sensor_schema(
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            icon="mdi:information-outline",
        ),
        # esp32-proflame: on when the radio did not keep its settings at start
        # or the last transmissions failed (see radio_problem_ in the header).
        cv.Optional(CONF_RADIO_PROBLEM): binary_sensor.binary_sensor_schema(
            device_class=DEVICE_CLASS_PROBLEM,
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            icon="mdi:radio-tower",
        ),
        # esp32-proflame: how many times the runtime limit turned the fire off
        # since the controller started. Counts up; restarts at 0 on reboot.
        cv.Optional(CONF_RUNTIME_LIMIT_CUTOFFS): sensor.sensor_schema(
            accuracy_decimals=0,
            state_class=STATE_CLASS_TOTAL_INCREASING,
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            icon="mdi:timer-off-outline",
        ),
        cv.Optional(CONF_EXTEND): button.button_schema(
            ProFlame2ExtendButton, icon="mdi:timer-plus-outline"
        ),
        cv.Optional(CONF_EMERGENCY_OFF): button.button_schema(
            ProFlame2EmergencyOffButton, icon="mdi:fire-off"
        ),
        cv.Optional(CONF_ECC_CONSTANTS, default=ECC_DEFAULTS): ECC_SCHEMA,
        cv.Optional(CONF_POWER): switch.switch_schema(ProFlame2PowerSwitch),
        cv.Optional(CONF_PILOT): switch.switch_schema(ProFlame2PilotSwitch),
        cv.Optional(CONF_AUX): switch.switch_schema(ProFlame2AuxSwitch),
        cv.Optional(CONF_SECONDARY_FLAME): switch.switch_schema(
            ProFlame2SecondaryFlameSwitch
        ),
        cv.Optional(CONF_FLAME): number.number_schema(ProFlame2FlameNumber),
        cv.Optional(CONF_FAN): number.number_schema(ProFlame2FanNumber),
        cv.Optional(CONF_LIGHT): LIGHT_SCHEMA,
        cv.Optional(CONF_PAIR): button.button_schema(ProFlame2PairButton),
        cv.Optional(CONF_PAIR_CONFIRM): button.button_schema(ProFlame2PairConfirmButton),
        cv.Optional(CONF_PAIR_CANCEL): button.button_schema(ProFlame2PairCancelButton),
        cv.Optional(CONF_SERIAL_NUMBER_SENSOR): text_sensor.text_sensor_schema(
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            icon="mdi:identifier",
        ),
        cv.Optional(CONF_ECC_CONSTANTS_SENSOR): text_sensor.text_sensor_schema(
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            icon="mdi:key-variant",
        ),
        cv.Optional(CONF_PAIRING_SOURCE_SENSOR): text_sensor.text_sensor_schema(
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            icon="mdi:database-search",
        ),
    }
).extend(spi.spi_device_schema())


async def _add_switch(parent, conf, parent_setter):
    """Register a proflame2 switch entity, set its parent, and bind it
    to the parent component via the supplied setter (e.g.
    ``var.set_power_switch``)."""
    sw = cg.new_Pvariable(conf[CONF_ID])
    await cg.register_component(sw, conf)
    await switch.register_switch(sw, conf)
    cg.add(sw.set_parent(parent))
    cg.add(parent_setter(sw))
    return sw


async def _add_number(parent, conf, parent_setter, *, min_value, max_value, step, default=None):
    """Register a proflame2 number entity. ``parent_setter`` may be None
    for config-only numbers (e.g. ProFlame2ConfigNumber) that don't have
    a parent back-reference and aren't bound back to the parent."""
    num = cg.new_Pvariable(conf[CONF_ID])
    await cg.register_component(num, conf)
    await number.register_number(
        num, conf, min_value=min_value, max_value=max_value, step=step
    )
    if default is not None:
        cg.add(num.set_default_value(default))
    if parent_setter is not None:
        cg.add(num.set_parent(parent))
        cg.add(parent_setter(num))
    return num


async def _add_button(parent, conf):
    """Register a proflame2 button entity bound only to the parent."""
    btn = cg.new_Pvariable(conf[CONF_ID])
    await cg.register_component(btn, conf)
    await button.register_button(btn, conf)
    cg.add(btn.set_parent(parent))
    return btn


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await spi.register_spi_device(var, config)
    
    # Set serial number (optional: pairing can supply it instead)
    # A serial of 0 is the placeholder in secrets.example.yaml: treat it as
    # "not configured" so nothing is sent until pairing.
    if config.get(CONF_SERIAL_NUMBER, 0) != 0:
        cg.add(var.set_serial_number(config[CONF_SERIAL_NUMBER]))

    cg.add(var.set_runtime_limit_s(int(config[CONF_RUNTIME_LIMIT])))
    d = config[CONF_DEFAULTS]
    cg.add(
        var.set_defaults(
            d["flame"], d["fan"], d["light"], d["secondary_flame"], d["aux"],
            d["pilot"] == "cpi",
        )
    )
    if CONF_RUNTIME_LIMIT_NUMBER in config:
        await _add_number(
            var, config[CONF_RUNTIME_LIMIT_NUMBER], var.set_runtime_limit_number,
            min_value=0.5, max_value=24, step=0.5,
        )
    if CONF_REMAINING_RUNTIME in config:
        s = await sensor.new_sensor(config[CONF_REMAINING_RUNTIME])
        cg.add(var.set_remaining_runtime_sensor(s))
    if CONF_LAST_OFF_REASON in config:
        ts = await text_sensor.new_text_sensor(config[CONF_LAST_OFF_REASON])
        cg.add(var.set_last_off_reason_sensor(ts))
    if CONF_RADIO_PROBLEM in config:
        bs = await binary_sensor.new_binary_sensor(config[CONF_RADIO_PROBLEM])
        cg.add(var.set_radio_problem_sensor(bs))
    if CONF_RUNTIME_LIMIT_CUTOFFS in config:
        s = await sensor.new_sensor(config[CONF_RUNTIME_LIMIT_CUTOFFS])
        cg.add(var.set_runtime_limit_cutoffs_sensor(s))
    if CONF_EXTEND in config:
        await _add_button(var, config[CONF_EXTEND])
    if CONF_EMERGENCY_OFF in config:
        await _add_button(var, config[CONF_EMERGENCY_OFF])

    # ECC pairing constants
    ecc = config[CONF_ECC_CONSTANTS]
    cg.add(
        var.set_ecc_constants(
            ecc[CONF_ECC_C1],
            ecc[CONF_ECC_D1],
            ecc[CONF_ECC_C2],
            ecc[CONF_ECC_D2],
        )
    )
    
    # Configure GDO0 pin if provided
    if CONF_GDO0_PIN in config:
        pin = await cg.gpio_pin_expression(config[CONF_GDO0_PIN])
        cg.add(var.set_gdo0_pin(pin))

    # T-Embed CC1101 board-quirk pins. Driven before SPI starts so the radio
    # rail is powered and the antenna switch is routed for 315 MHz before the
    # first register access.
    if CONF_PWR_EN_PIN in config:
        pin = await cg.gpio_pin_expression(config[CONF_PWR_EN_PIN])
        cg.add(var.set_pwr_en_pin(pin))
    if CONF_ANT_SW0_PIN in config:
        pin = await cg.gpio_pin_expression(config[CONF_ANT_SW0_PIN])
        cg.add(var.set_ant_sw0_pin(pin))
    if CONF_ANT_SW1_PIN in config:
        pin = await cg.gpio_pin_expression(config[CONF_ANT_SW1_PIN])
        cg.add(var.set_ant_sw1_pin(pin))
    
    # Configure power switch
    if CONF_POWER in config:
        await _add_switch(var, config[CONF_POWER], var.set_power_switch)

    # Configure pilot switch
    if CONF_PILOT in config:
        await _add_switch(var, config[CONF_PILOT], var.set_pilot_switch)

    # Configure aux switch
    if CONF_AUX in config:
        await _add_switch(var, config[CONF_AUX], var.set_aux_switch)

    # Configure secondary flame switch
    if CONF_SECONDARY_FLAME in config:
        await _add_switch(
            var, config[CONF_SECONDARY_FLAME], var.set_secondary_flame_switch
        )

    # Configure flame number
    if CONF_FLAME in config:
        await _add_number(
            var, config[CONF_FLAME], var.set_flame_number,
            min_value=0, max_value=6, step=1,
        )

    # Configure fan number
    if CONF_FAN in config:
        await _add_number(
            var, config[CONF_FAN], var.set_fan_number,
            min_value=0, max_value=6, step=1,
        )
    
    # Configure light entity (brightness 0–100% maps to fireplace levels 1–6)
    if CONF_LIGHT in config:
        conf = config[CONF_LIGHT]
        out = cg.new_Pvariable(conf[CONF_OUTPUT_ID])
        await light.register_light(out, conf)
        cg.add(out.set_parent(var))
        light_state = await cg.get_variable(conf[CONF_ID])
        cg.add(var.set_light_state(light_state))

    if CONF_PAIR in config:
        await _add_button(var, config[CONF_PAIR])

    if CONF_PAIR_CONFIRM in config:
        await _add_button(var, config[CONF_PAIR_CONFIRM])

    if CONF_PAIR_CANCEL in config:
        await _add_button(var, config[CONF_PAIR_CANCEL])

    # Diagnostic text sensors — populated by the C++ component at setup() once
    # the NVS-vs-YAML resolution is done, and re-published on a successful
    # learn-mode commit.
    if CONF_SERIAL_NUMBER_SENSOR in config:
        ts = await text_sensor.new_text_sensor(config[CONF_SERIAL_NUMBER_SENSOR])
        cg.add(var.set_serial_number_sensor(ts))
    if CONF_ECC_CONSTANTS_SENSOR in config:
        ts = await text_sensor.new_text_sensor(config[CONF_ECC_CONSTANTS_SENSOR])
        cg.add(var.set_ecc_constants_sensor(ts))
    if CONF_PAIRING_SOURCE_SENSOR in config:
        ts = await text_sensor.new_text_sensor(config[CONF_PAIRING_SOURCE_SENSOR])
        cg.add(var.set_pairing_source_sensor(ts))
