# Scope mappings managed here. The other custom mappings are still UI-only and looked up in lookups.tf.

# OpenCloud assigns its role from the `roles` claim on every login (PROXY_ROLE_ASSIGNMENT_DRIVER=oidc).
# The mapping uses the `profile` scope, which every OpenCloud client asks for, so the desktop and
# mobile apps get the claim without requesting an extra scope.
resource "authentik_property_mapping_provider_scope" "opencloud_roles" {
  name        = "OpenCloud roles"
  scope_name  = "profile"
  description = "OpenCloud role"
  expression  = <<-EOT
    if ak_is_group_member(request.user, name="admin"):
        return {"roles": ["opencloudAdmin"]}
    return {"roles": ["opencloudUser"]}
  EOT
}
