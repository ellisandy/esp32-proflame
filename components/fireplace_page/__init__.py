"""Data for the custom web page (firmware/web): the last 24 hours of room
temperature and flame, and an optional owner's name and logo for the header.

Served as GET /fireplace.json behind the same login as the page. Read-only:
nothing here can change the fireplace.
"""

import json
from pathlib import Path

import esphome.codegen as cg
from esphome.components import proflame2, sensor, web_server_base
from esphome.components.web_server_base import CONF_WEB_SERVER_BASE_ID
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_NAME
from esphome.core import CORE

DEPENDENCIES = ["network", "proflame2"]
AUTO_LOAD = ["sensor", "web_server_base"]

CONF_BRAND = "brand"
CONF_FIREPLACE = "fireplace"
CONF_LOGO = "logo"
CONF_TAGLINE = "tagline"
CONF_TEMPERATURE = "temperature"

FireplacePage = cg.esphome_ns.namespace("fireplace_page").class_(
    "FireplacePage", cg.Component
)

BRAND_SCHEMA = cv.Schema(
    {
        cv.Required(CONF_NAME): cv.string_strict,
        cv.Optional(CONF_TAGLINE, default=""): cv.string_strict,
        # An SVG file, relative to the main YAML. It is drawn in the accent
        # colour, so use fill="currentColor".
        cv.Optional(CONF_LOGO): cv.file_,
    }
)

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(FireplacePage),
        cv.GenerateID(CONF_WEB_SERVER_BASE_ID): cv.use_id(
            web_server_base.WebServerBase
        ),
        cv.GenerateID(CONF_FIREPLACE): cv.use_id(proflame2.ProFlame2Component),
        cv.Optional(CONF_TEMPERATURE): cv.use_id(sensor.Sensor),
        cv.Optional(CONF_BRAND): BRAND_SCHEMA,
    }
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    base = await cg.get_variable(config[CONF_WEB_SERVER_BASE_ID])
    fireplace = await cg.get_variable(config[CONF_FIREPLACE])
    var = cg.new_Pvariable(config[CONF_ID], base, fireplace)
    await cg.register_component(var, config)
    if CONF_TEMPERATURE in config:
        cg.add(var.set_temperature(await cg.get_variable(config[CONF_TEMPERATURE])))
    if brand := config.get(CONF_BRAND):
        out = {"name": brand[CONF_NAME], "tagline": brand[CONF_TAGLINE]}
        if CONF_LOGO in brand:
            path = Path(CORE.relative_config_path(brand[CONF_LOGO]))
            out["logo"] = path.read_text(encoding="utf-8").strip()
        cg.add(var.set_brand_json(json.dumps(out, separators=(",", ":"))))
