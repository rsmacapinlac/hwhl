# ============================================
# Proxmox Connection Variables
# ============================================

variable "proxmox_endpoint" {
  description = "Proxmox API endpoint URL"
  type        = string
}

variable "proxmox_api_token" {
  description = "Proxmox API token in format user@realm!tokenid=secret"
  type        = string
  sensitive   = true
}

variable "proxmox_insecure" {
  description = "Skip TLS verification for self-signed certificates"
  type        = bool
  default     = false
}

variable "proxmox_node_ips" {
  description = "Map of Proxmox node names to their IP addresses for SSH commands"
  type        = map(string)
  default     = {}
}

# ============================================
# Global Settings
# ============================================

variable "homelab_domain" {
  description = "Domain name for the homelab"
  type        = string
}

variable "timezone" {
  description = "Timezone for containers"
  type        = string
  default     = "America/Vancouver"
}

variable "default_gateway" {
  description = "Default gateway IP address"
  type        = string
}

variable "default_nameserver" {
  description = "Default nameservers (comma-separated)"
  type        = string
}

variable "root_password" {
  description = "Root password for LXC containers"
  type        = string
  sensitive   = true
}

# ============================================
# SSH Configuration
# ============================================

variable "ssh_public_key_file" {
  description = "Path to SSH public key file"
  type        = string
  default     = "~/.ssh/id_rsa.pub"
}

# ============================================
# LXC Template Configuration
# ============================================

variable "debian_template" {
  description = "Proxmox LXC template for Debian"
  type        = string
}

variable "datastore" {
  description = "Proxmox datastore for container disks"
  type        = string
  default     = "local-lvm"
}

variable "network_bridge" {
  description = "Proxmox network bridge"
  type        = string
  default     = "vmbr0"
}

# ============================================
# Container Definitions
# ============================================

variable "services_containers" {
  description = "Map of service container configurations with flexible resource allocation"
  type = map(object({
    vmid           = number
    node           = string
    ip_address     = string
    gateway        = string
    nameserver     = string
    datastore      = optional(string) # Overrides var.datastore for this container
    disk_size      = optional(number, 64)
    cores          = optional(number, 2)
    memory         = optional(number, 4096)
    swap           = optional(number, 8192)
    startup_order  = optional(number, 4)
    ansible_groups = optional(list(string), []) # Groups for Ansible inventory
    extra_tags     = optional(list(string), []) # Additional Proxmox tags
    tun_device     = optional(bool, false)      # Enable /dev/net/tun for VPN containers
    nvidia_gpu     = optional(bool, false)      # Pass the node's NVIDIA GPU into the container
    intel_gpu      = optional(bool, false)      # Pass the node's Intel iGPU render node into the container
    started        = optional(bool, true)       # false keeps a container stopped on every apply
    mount_points = optional(list(object({
      host_path      = string
      container_path = string
      shared         = optional(bool, false) # true for NFS paths mounted on every node
    })), [])
  }))
  default = {}
}

# ============================================
# Virtual Machines
# ============================================

variable "vm_cloud_image_url" {
  description = "Cloud image downloaded to each VM node's iso storage and imported as the boot disk"
  type        = string
  default     = "https://cloud-images.ubuntu.com/releases/26.04/release/ubuntu-26.04-server-cloudimg-amd64.img"
}

variable "vm_image_datastore" {
  description = "Node-local datastore with iso content that holds the downloaded cloud image"
  type        = string
  default     = "local"
}

variable "services_vms" {
  description = "Map of QEMU VMs (for workloads that need their own kernel)"
  type = map(object({
    vmid            = number
    node            = string
    ip_address      = string
    gateway         = string
    nameserver      = string
    datastore       = optional(string) # Overrides var.datastore for this VM
    disk_size       = optional(number, 64)
    cores           = optional(number, 2)
    memory          = optional(number, 4096) # MB, maximum
    memory_min      = optional(number, 0)    # MB, balloon floor (0 = no ballooning)
    startup_order   = optional(number, 4)
    ansible_groups  = optional(list(string), [])
    extra_tags      = optional(list(string), [])
    started         = optional(bool, true)
    cloud_init_user = optional(string, "ubuntu")
    agent_enabled   = optional(bool, false) # true once qemu-guest-agent is installed
  }))
  default = {}
}
