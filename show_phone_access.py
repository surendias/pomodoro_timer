#!/usr/bin/env python3
"""Print the local URL and PIN needed to pair a phone."""

from web_server import access_config, lan_address

config = access_config()
print(f"Phone URL: http://{lan_address()}:8765")
print(f"Pairing PIN: {config['pin']}")
