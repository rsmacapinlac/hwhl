# ============================================
# VM Module - Variables
# ============================================

variable "name" {
  description = "VM hostname"
  type        = string
}

variable "vmid" {
  description = "Proxmox VM ID"
  type        = number
}

variable "node" {
  description = "Proxmox node to create the VM on"
  type        = string
}

variable "image_file_id" {
  description = "Cloud image to import as the boot disk (e.g. local:iso/ubuntu-26.04-server-cloudimg-amd64.img)"
  type        = string
}

variable "datastore" {
  description = "Datastore for the boot disk and cloud-init drive"
  type        = string
}

variable "disk_size" {
  description = "Boot disk size in GB (must be at least the image's size)"
  type        = number
}

variable "cores" {
  description = "Number of vCPUs"
  type        = number
}

variable "memory" {
  description = "Maximum memory in MB"
  type        = number
}

variable "memory_min" {
  description = "Balloon floor in MB: the host can reclaim memory down to this. 0 disables ballooning."
  type        = number
}

variable "ip_address" {
  description = "IPv4 address in CIDR notation"
  type        = string
}

variable "gateway" {
  description = "IPv4 gateway"
  type        = string
}

variable "nameserver" {
  description = "Comma-separated DNS servers"
  type        = string
}

variable "dns_domain" {
  description = "DNS search domain"
  type        = string
  default     = ""
}

variable "network_bridge" {
  description = "Network bridge"
  type        = string
}

variable "cloud_init_user" {
  description = "Cloud-init login user (Ubuntu cloud images block root SSH)"
  type        = string
}

variable "ssh_public_key" {
  description = "SSH public key for the cloud-init user"
  type        = string
}

variable "startup_order" {
  description = "Boot order on the node"
  type        = number
}

variable "tags" {
  description = "Proxmox tags"
  type        = list(string)
  default     = []
}

variable "started" {
  description = "Whether the VM should be running"
  type        = bool
  default     = true
}

variable "agent_enabled" {
  description = "Use the QEMU guest agent. Leave false until the agent is installed in the guest, or Terraform waits for it on every apply."
  type        = bool
  default     = false
}
