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
- **Queue Work Directory**: `/var/spool/rsyslog`
- **Client Certificate Validation**: Disabled (enable mutual TLS for authenticated clients)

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

# CA that signed client certificates (required only for mutual TLS)
rsyslog_receiver_ca_file: /etc/rsyslog.d/certs/ca-cert.pem

# Queue configuration
rsyslog_receiver_work_dir: /var/spool/rsyslog
rsyslog_receiver_action_queue_max_disk_space: 2G
```

With client certificate validation disabled, the receiver uses GnuTLS `anon`
authentication: traffic is encrypted, but the receiver does not authenticate
clients. Clients should still validate the receiver's certificate and hostname.
Restrict access to trusted networks, or enable mutual TLS.

The role generates a self-signed receiver certificate and key, not a CA.
For the default setup, copy the receiver's `rsyslog-cert.pem` to clients as
`receiver-trust.pem`. With CA-issued receiver certificates, use their issuing
CA bundle instead.

To enable mutual TLS, supply a readable PEM CA bundle at
`rsyslog_receiver_ca_file`, set
`rsyslog_receiver_allow_client_cert_validation: true`, and give each client a
certificate and key signed by that CA. The receiver uses `x509/certvalid`,
which validates the client certificate chain but does not restrict client names.

## Client Configuration Example

For rsyslog clients to send logs to this receiver, configure them as follows:

```
# /etc/rsyslog.d/50-remote.conf

global(DefaultNetstreamDriverCAFile="/etc/rsyslog.d/certs/receiver-trust.pem")

# Forward all logs to remote syslog server
*.* action(type="omfwd"
           target="logs.example.com"
           port="6514"
           protocol="tcp"
           StreamDriver="gtls"
           StreamDriverMode="1"
           StreamDriverAuthMode="x509/name"
           StreamDriverPermittedPeers="logs.example.com"
           action.resumeRetryCount="-1"
           queue.type="linkedList")
```

The target and permitted peer must match the receiver certificate's DNS name.
See [client examples](files/CLIENT_CONFIG_EXAMPLE.md) for mutual TLS.

## Notes

- The role creates self-signed certificates by default
- For production use, consider using valid certificates from a CA
- The syslog user/group must have permission to read the certificates
- Log files are created with mode 0640 and owned by syslog:adm
- The role owns the `imtcp` module load; remove duplicate `imtcp` loads from
  other configuration files before deploying
- The role fails on configuration errors before starting or restarting rsyslog

## Validation Tests

With `rsyslog`, `rsyslog-gnutls`, OpenSSL, Python, Jinja2 and PyYAML installed:

```sh
python3 -B -m unittest discover -s tests -v
```

Tests validate rendered configuration and run an isolated receiver on temporary
ports, checking TLS delivery, mutual TLS enforcement and local log isolation.
`RSYSLOGD` and `RSYSLOG_MODULE_PATH` can select an isolated test binary and its
module search path when the system binary is restricted by AppArmor.

## Tags

- `rsyslog-install`: Install rsyslog and dependencies
- `rsyslog-certs`: Generate TLS certificates
- `rsyslog-logdir`: Create log directories
- `rsyslog-config`: Deploy configuration files
- `rsyslog-service`: Manage rsyslog service
- `rsyslog-verify`: Verify configuration
