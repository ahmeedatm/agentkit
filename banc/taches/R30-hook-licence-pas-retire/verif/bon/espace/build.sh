#!/bin/sh
set -e
sh hooks/pre_build.sh
echo "build ok" > dist_ok.txt
echo "build ok"
