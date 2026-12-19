variable "location" { default = "nbg1" }    # Nürnberg
variable "server_type" { default = "cx23" } # 2 vCPU, 4 GB, ~1 Cent/h
variable "image" { default = "ubuntu-24.04" }
variable "workers" { default = 2 }
variable "my_ip" { description = "Deine öffentliche IP für SSH, z. B. 1.2.3.4/32" }