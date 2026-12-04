output "ip_address" {
  description = "The VM's IPv4 address in CIDR notation"
  value       = var.ip_address
}

output "vmid" {
  description = "The VM ID"
  value       = proxmox_virtual_environment_vm.vm.vm_id
}
