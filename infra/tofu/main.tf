resource "hcloud_ssh_key" "bootcamp" {
  name       = "bootcamp"
  public_key = file("~/.ssh/hetzner_bootcamp.pub")
}

resource "hcloud_network" "k8s" {
  name     = "k8s-net"
  ip_range = "10.0.0.0/16"
}

resource "hcloud_network_subnet" "nodes" {
  network_id   = hcloud_network.k8s.id
  type         = "cloud"
  network_zone = "eu-central"
  ip_range     = "10.0.1.0/24"
}

resource "hcloud_firewall" "admin_access" {
  name = "admin_access"
  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "22"
    source_ips = [var.my_ip]
  }
}

resource "hcloud_firewall" "api_access" {
  name = "api_access"
  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "6443"
    source_ips = [var.my_ip]
  }
}

resource "hcloud_server" "cp" {
  name         = "cp-1"
  server_type  = var.server_type
  image        = var.image
  location     = var.location
  ssh_keys     = [hcloud_ssh_key.bootcamp.id]
  firewall_ids = [hcloud_firewall.admin_access.id, hcloud_firewall.api_access.id]
  user_data    = file("${path.module}/cloud-init.yaml")
  labels       = { role = "control-plane", bootcamp = "true" }
  network {
    network_id = hcloud_network.k8s.id
    ip         = "10.0.1.10"
  }
  depends_on = [hcloud_network_subnet.nodes]
}

resource "hcloud_server" "worker" {
  count        = var.workers
  name         = "worker-${count.index + 1}"
  server_type  = var.server_type
  image        = var.image
  location     = var.location
  ssh_keys     = [hcloud_ssh_key.bootcamp.id]
  firewall_ids = [hcloud_firewall.admin_access.id]
  user_data    = file("${path.module}/cloud-init.yaml")
  labels       = { role = "worker", bootcamp = "true" }
  network {
    network_id = hcloud_network.k8s.id
    ip         = "10.0.1.${21 + count.index}"
  }
  depends_on = [hcloud_network_subnet.nodes]
}

moved {
  from = hcloud_firewall.ssh_only
  to   = hcloud_firewall.admin_access
}