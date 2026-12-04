# ============================================
# Proxmox Provider Configuration
# ============================================

provider "proxmox" {
  endpoint  = var.proxmox_endpoint
  api_token = var.proxmox_api_token
  insecure  = var.proxmox_insecure

  # Used for VM disk imports. Root on each node trusts the agent's key.
  ssh {
    agent    = true
    username = "root"

    dynamic "node" {
      for_each = var.proxmox_node_ips
      content {
        name    = node.key
        address = node.value
      }
    }
  }
}
