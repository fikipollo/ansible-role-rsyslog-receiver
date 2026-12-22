# Rsyslog Receiver Role

This Ansible role configures a Linux server as an rsyslog receiver with TLS/SSL support.

## Features

- **TLS/SSL Support**: Secure log transmission using GnuTLS
- **Organized Log Storage**: Logs organized by hostname and application name
- **Self-Signed Certificates**: Automatic generation of self-signed TLS certificates
- **Queue Management**: High-performance queue configuration for handling high log volumes
- **Multiple Input Methods**: Supports TLS/TCP, TCP, and UDP log reception
- **Automatic Directory Creation**: Creates log directories and manages permissions

## Default Configuration

- **TLS Port**: 6514
- **TCP Port**: 514 (optional)
- **UDP Port**: 514 (optional)
- **Log Directory**: `/var/log/remote`
- **Certificate Directory**: `/etc/rsyslog.d/certs`
- **Certificate CN**: `{{ ansible_fqdn }}`
- **Certificate Validity**: 10 years (3650 days)

## Directory Structure

Remote logs are stored in the following structure:

```
/var/log/remote/
├── hostname1/
│   ├── application1/
│   │   └── 2026-12-21.log
│   └── application2/
│       └── 2026-12-21.log
└── hostname2/
    └── ...
```

## Usage

Install the `community.crypto` collection on the Ansible controller:

```sh
ansible-galaxy collection install community.crypto
```

Choose a collection version compatible with your Ansible version. Certificate
generation also requires Python's `cryptography` library on the managed host;
the role installs the distribution's `python3-cryptography` package.

Add this role to your playbook:

```yaml
- name: Configure rsyslog receiver
  hosts: monitor_servers
  become: true
  roles:
    - ansible-role-rsyslog-receiver
```

## Variables

### Required Variables
None - all variables have sensible defaults.

### Optional Variables

```yaml
# Custom log directory
rsyslog_receiver_log_dir: /var/log/remote

# TLS Port
rsyslog_receiver_port: 6514

# Enable certificate generation
rsyslog_receiver_generate_certs: true

# Certificate common name
rsyslog_receiver_cert_cn: "logs.example.com"

# Enable mutual TLS (client certificate validation)
rsyslog_receiver_allow_client_cert_validation: false

# Queue configuration
rsyslog_receiver_action_queue_max_disk_space: 2G
```

## Client Configuration Example

For rsyslog clients to send logs to this receiver, configure them as follows:

```
# /etc/rsyslog.d/50-remote.conf

# Load tcp output module
module(load="imuxsock")

# Configure TLS connection to remote syslog server
$DefaultNetstreamDriver gtls
$DefaultNetstreamDriverCAFile /path/to/ca-cert.pem
$DefaultNetstreamDriverCertFile /path/to/client-cert.pem
$DefaultNetstreamDriverKeyFile /path/to/client-key.pem
$DefaultNetstreamDriverAuthMode x509/certvalid

# Forward all logs to remote syslog server
*.* @@(o,bd,retry="5") logs.example.com:6514
```

## Notes

- The role creates self-signed certificates by default
- For production use, consider using valid certificates from a CA
- The syslog user/group must have permission to read the certificates
- Log files are created with mode 0640 and owned by syslog:adm
- The role verifies rsyslog configuration after installation

## Tags

- `rsyslog-install`: Install rsyslog and dependencies
- `rsyslog-certs`: Generate TLS certificates
- `rsyslog-logdir`: Create log directories
- `rsyslog-config`: Deploy configuration files
- `rsyslog-service`: Manage rsyslog service
- `rsyslog-verify`: Verify configuration
