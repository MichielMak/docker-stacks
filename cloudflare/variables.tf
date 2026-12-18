variable "domain" {
  type    = string
  default = "makstra.nl"
}

variable "traefik_lan_ip" {
  description = "LAN address where Traefik publishes port 443 (the TrueNAS host). Target of the internal wildcard record."
  type        = string
  default     = "192.168.178.4"
}

variable "account_id" {
  type = string
}

variable "zone_id" {
  type = string
}

variable "tunnel_id" {
  type = string
}

variable "access_guest_emails" {
  description = "Email addresses outside the Authentik users group that may log in to apps with guests = true. JSON list, from the ACCESS_GUEST_EMAILS secret."
  type        = list(string)
  sensitive   = true
}

variable "github_token" {
  description = "GitHub token for reading api.github.com/meta. Optional: without it the request is anonymous and limited per IP address. CI passes the workflow's GITHUB_TOKEN."
  type        = string
  default     = ""
  sensitive   = true
}
