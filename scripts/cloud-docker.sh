#!/bin/sh
set -eu
docker --host=unix:///var/run/docker.sock build --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t colour-grade-studio .
