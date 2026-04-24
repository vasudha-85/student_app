#!/bin/bash
set -x

echo "Step 1: Recovering device..."
pyocd cmd -t nrf52833 --frequency=100000 -c "reinit; halt; nrf52_recover" || echo "Recovery command failed, continuing..."

sleep 2

echo "Step 2: Flashing firmware..."
pyocd flash -t nrf52833 --frequency=1000000 build/zephyr/zephyr.hex

echo "Step 3: Resetting..."
pyocd cmd -t nrf52833 -c "reset"

echo "Done!"
