output "control_plane" { value = { public = hcloud_server.cp.ipv4_address, private = one(hcloud_server.cp.network[*].ip) } }
output "workers" {
  value = { for w in hcloud_server.worker : w.name => w.ipv4_address }
}