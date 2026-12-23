"""Optional: the web server answers only the addresses you list.

Meant for a controller whose page is reached through a reverse proxy: list the
proxy (and a metrics scraper, if it has another address) and everyone else gets
403, before any login. The setup hotspot keeps working. Home Assistant (native
API) and OTA updates don't use the web server, so they aren't affected.
Without a web_access: block the page answers the whole network, as before.
"""

import esphome.codegen as cg
from esphome.components import web_server_base
from esphome.components.web_server_base import CONF_WEB_SERVER_BASE_ID
import esphome.config_validation as cv
from esphome.const import CONF_ID

DEPENDENCIES = ["network", "web_server_base"]

CONF_ALLOWED_IPS = "allowed_ips"
CONF_NETWORKS_ID = "networks_id"

web_access_ns = cg.esphome_ns.namespace("web_access")
WebAccess = web_access_ns.class_("WebAccess", cg.Component)
Network = web_access_ns.struct("Network")

CONFIG_SCHEMA = cv.All(
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(WebAccess),
            cv.GenerateID(CONF_NETWORKS_ID): cv.declare_id(Network),
            cv.GenerateID(CONF_WEB_SERVER_BASE_ID): cv.use_id(
                web_server_base.WebServerBase
            ),
            # IPv4 addresses, or ranges such as 192.0.2.0/24.
            cv.Required(CONF_ALLOWED_IPS): cv.All(
                cv.ensure_list(cv.ipv4network), cv.Length(min=1)
            ),
        }
    ).extend(cv.COMPONENT_SCHEMA),
    cv.only_on_esp32,
)


async def to_code(config):
    base = await cg.get_variable(config[CONF_WEB_SERVER_BASE_ID])
    allowed = config[CONF_ALLOWED_IPS]
    networks = cg.static_const_array(
        config[CONF_NETWORKS_ID],
        [
            cg.StructInitializer(
                Network,
                ("address", int(n.network_address)),
                ("mask", int(n.netmask)),
            )
            for n in allowed
        ],
    )
    var = cg.new_Pvariable(config[CONF_ID], base, networks, len(allowed))
    await cg.register_component(var, config)
