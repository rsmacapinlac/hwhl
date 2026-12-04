# ============================================
# Virtual Machines
# ============================================
# QEMU VMs for workloads that should not share the host kernel (e.g. AI agents
# that run shell and browser tools). Defined in var.services_vms; they join the
# generated Ansible inventory like containers.

# One copy of the cloud image per node that hosts a VM
resource "proxmox_virtual_environment_download_file" "vm_cloud_image" {
  for_each = toset([for name, vm in var.services_vms : vm.node])

  node_name    = each.key
  datastore_id = var.vm_image_datastore
  content_type = "iso"
  url          = var.vm_cloud_image_url
  file_name    = basename(var.vm_cloud_image_url)
  overwrite    = false
}

module "services_vms" {
  source   = "./modules/vm"
  for_each = var.services_vms

  name            = each.key
  vmid            = each.value.vmid
  node            = each.value.node
  image_file_id   = proxmox_virtual_environment_download_file.vm_cloud_image[each.value.node].id
  datastore       = coalesce(each.value.datastore, var.datastore)
  disk_size       = each.value.disk_size
  cores           = each.value.cores
  memory          = each.value.memory
  memory_min      = each.value.memory_min
  ip_address      = each.value.ip_address
  gateway         = each.value.gateway
  nameserver      = each.value.nameserver
  dns_domain      = var.homelab_domain
  network_bridge  = var.network_bridge
  cloud_init_user = each.value.cloud_init_user
  ssh_public_key  = local.ssh_public_key
  startup_order   = each.value.startup_order
  tags            = concat(local.common_tags, each.value.extra_tags)
  started         = each.value.started
  agent_enabled   = each.value.agent_enabled
}
