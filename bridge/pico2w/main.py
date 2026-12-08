"""Wi-Fi supervisor for the D3 di YNA relay on Raspberry Pi Pico 2 W."""

import asyncio

import network

from config import PHONE_IP, ROBOT_IP, SETUP_PC_IP, WIFI_PASSWORD, WIFI_SSID
from relay import Relay

PRIVATE_RANGES = (
    (0x0A000000, 0xFF000000),     # 10.0.0.0/8
    (0xAC100000, 0xFFF00000),     # 172.16.0.0/12
    (0xC0A80000, 0xFFFF0000),     # 192.168.0.0/16
)


def ipv4_number(address):
    parts = address.split(".")
    if len(parts) != 4:
        raise ValueError("Invalid IPv4 address: " + address)
    value = 0
    for part in parts:
        if not part.isdigit() or len(part) > 3:
            raise ValueError("Invalid IPv4 address: " + address)
        octet = int(part)
        if octet > 255 or str(octet) != part:
            raise ValueError("Invalid IPv4 address: " + address)
        value = (value << 8) | octet
    return value


def private_ipv4(address):
    value = ipv4_number(address)
    if not any(value & mask == prefix for prefix, mask in PRIVATE_RANGES):
        raise ValueError("Use a private IPv4 address: " + address)
    return value


def check_subnet(address, netmask, peers):
    local = private_ipv4(address)
    mask = ipv4_number(netmask)
    hosts = mask ^ 0xFFFFFFFF
    if mask == 0 or hosts < 3 or hosts & (hosts + 1):
        raise ValueError("Invalid LAN netmask: " + netmask)
    for peer in peers:
        host = peer & hosts
        if peer == local or peer & mask != local & mask or host in (0, hosts):
            raise ValueError("The Pico and configured devices need distinct addresses on the same LAN.")


async def run():
    if not WIFI_SSID or not WIFI_PASSWORD:
        raise ValueError("Set WIFI_SSID and WIFI_PASSWORD in config.py.")
    peers = [private_ipv4(PHONE_IP), private_ipv4(ROBOT_IP)]
    if SETUP_PC_IP:
        peers.append(private_ipv4(SETUP_PC_IP))
    if len(set(peers)) != len(peers):
        raise ValueError("Use distinct addresses for the phone, D3 and setup computer.")

    wifi = network.WLAN(network.WLAN.IF_STA)
    wifi.active(True)
    while True:
        relay = None
        try:
            if not wifi.isconnected():
                wifi.disconnect()
                wifi.connect(WIFI_SSID, WIFI_PASSWORD)
                for _ in range(30):
                    if wifi.isconnected():
                        break
                    await asyncio.sleep(1)
                else:
                    print("Waiting for Wi-Fi. Check SSID and signal.")
                    await asyncio.sleep(5)
                    continue

            address, netmask, _, _ = wifi.ifconfig()
            check_subnet(address, netmask, peers)
            relay = Relay(address, PHONE_IP)
            await relay.listen(335, 8335, ROBOT_IP)
            if SETUP_PC_IP:
                await relay.listen(8050, 8050, SETUP_PC_IP)
            while wifi.isconnected() and wifi.ifconfig()[:2] == (address, netmask):
                await asyncio.sleep(1)
        except (OSError, ValueError) as error:
            print("Pico relay:", error)
        finally:
            if relay is not None:
                await relay.close()
        await asyncio.sleep(5)


asyncio.run(run())
