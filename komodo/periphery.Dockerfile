# Komodo periphery with the sops binary, so stacks can use
# compose_cmd_wrapper = "sops exec-env secrets.sops.env '[[COMPOSE_COMMAND]]'"
# Keep the periphery version in sync with komodo-core in compose.yaml.
FROM ghcr.io/getsops/sops:v3.13.3-alpine@sha256:ae501277bf742f1662e0f881f43dd8fd6798b489a8058e921dbf6cda597140ea AS sops

FROM docker.io/moghtech/komodo-periphery:2.4.0@sha256:f7bc1821f469c3e689411467685d210a785e6a76cc51337113dbced26a5ddef3
COPY --from=sops /usr/local/bin/sops /usr/local/bin/sops
