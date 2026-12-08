#!/bin/sh
mkdir -p /app/data
python dashboard.py > /app/data/dashboard.log 2>&1 &
exec sleep infinity
