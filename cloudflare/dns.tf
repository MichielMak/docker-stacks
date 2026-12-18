# Internal services: every name without its own record resolves to Traefik on the LAN.
# DNS only (not proxied): Cloudflare can't reach a private IP. Off the LAN the name
# resolves but doesn't connect. The tunnel CNAMEs in tunnel.tf are more specific,
# so public hosts keep going through the tunnel.
resource "cloudflare_dns_record" "internal_wildcard" {
  zone_id = var.zone_id
  name    = "*.${var.domain}"
  type    = "A"
  content = var.traefik_lan_ip
  proxied = false
  ttl     = 300
  comment = "Internal services via Traefik on the LAN. Managed by OpenTofu (cloudflare/dns.tf)."
}
