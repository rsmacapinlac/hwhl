# ============================================
# VM Module - Main Resource
# ============================================
# A cloud-image VM configured by cloud-init (user, SSH key, static IP, DNS).
# Ansible takes over after first boot; see host-setup.yml.

resource "proxmox_virtual_environment_vm" "vm" {
  vm_id       = var.vmid
  name        = var.name
  node_name   = var.node
  description = "Managed by Terraform"
  tags        = var.tags

  on_boot         = true
  started         = var.started
  stop_on_destroy = true

  startup {
    order      = var.startup_order
    up_delay   = 30
    down_delay = 30
  }

  machine       = "q35"
  scsi_hardware = "virtio-scsi-single"

  operating_system {
    type = "l26"
  }

  cpu {
    cores = var.cores
    type  = "x86-64-v2-AES"
  }

  memory {
    dedicated = var.memory
    floating  = var.memory_min
  }

  agent {
    enabled = var.agent_enabled
  }

  # Boot disk imported from the cloud image (the provider imports it over SSH)
  disk {
    datastore_id = var.datastore
    file_id      = var.image_file_id
    interface    = "scsi0"
    size         = var.disk_size
    discard      = "on"
    iothread     = true
    ssd          = true
  }

  network_device {
    bridge = var.network_bridge
    model  = "virtio"
  }

  # Cloud images log to the serial console
  serial_device {}

  initialization {
    datastore_id = var.datastore

    ip_config {
      ipv4 {
        address = var.ip_address
        gateway = var.gateway
      }
    }

    dns {
      domain  = var.dns_domain != "" ? var.dns_domain : null
      servers = split(",", replace(var.nameserver, " ", ""))
    }

    user_account {
      username = var.cloud_init_user
      keys     = [var.ssh_public_key]
    }
  }

  lifecycle {
    # A newer cloud image must not replace an existing VM's disk, and
    # cloud-init only matters on first boot
    ignore_changes = [
      disk[0].file_id,
      initialization,
    ]
  }
}
