# Example Rsyslog Client Configuration for TLS

This file shows how to configure a remote client to send logs to the rsyslog receiver using TLS.

## Prerequisites

1. Obtain the CA certificate from the rsyslog receiver
2. If using mutual TLS, also obtain a client certificate and key

## Client Configuration

### Method 1: TLS with Server Certificate Validation (Recommended)

**File**: `/etc/rsyslog.d/50-remote-tls.conf`

```
# Load necessary modules
module(load="imuxsock")  # local message input
module(load="imklog")    # kernel logging

# Set default driver to use TLS
$DefaultNetstreamDriver gtls

# Point to the CA certificate to validate server
$DefaultNetstreamDriverCAFile /etc/rsyslog.d/certs/ca-cert.pem

# If using mutual TLS, uncomment the following:
# $DefaultNetstreamDriverCertFile /etc/rsyslog.d/certs/client-cert.pem
# $DefaultNetstreamDriverKeyFile /etc/rsyslog.d/certs/client-key.pem
# $DefaultNetstreamDriverAuthMode x509/certvalid

# Forward all messages to the remote syslog server over TLS
*.* @@(o,bd,retry="5") logs.example.com:6514
```

### Method 2: TLS with Mutual Certificate Authentication

**File**: `/etc/rsyslog.d/50-remote-tls-mutual.conf`

```
# Load necessary modules
module(load="imuxsock")  # local message input
module(load="imklog")    # kernel logging

# Set default driver to use TLS
$DefaultNetstreamDriver gtls

# CA certificate for server validation
$DefaultNetstreamDriverCAFile /etc/rsyslog.d/certs/ca-cert.pem

# Client certificate for mutual TLS
$DefaultNetstreamDriverCertFile /etc/rsyslog.d/certs/client-cert.pem
$DefaultNetstreamDriverKeyFile /etc/rsyslog.d/certs/client-key.pem

# Enable mutual TLS authentication
$DefaultNetstreamDriverAuthMode x509/certvalid

# Forward all messages to the remote syslog server
*.* @@(o,bd,retry="5") logs.example.com:6514
```

### Method 3: Plain TCP (Less Secure - Use Only if TLS is Not Possible)

**File**: `/etc/rsyslog.d/50-remote-tcp.conf`

```
# Load necessary modules
module(load="imuxsock")  # local message input
module(load="imklog")    # kernel logging

# Forward all messages to the remote syslog server over TCP
*.* @@logs.example.com:514
```

## Installation Steps

1. Copy the appropriate configuration to your client:

```bash
sudo cp 50-remote-tls.conf /etc/rsyslog.d/
```

2. Copy the CA certificate to the client:

```bash
sudo mkdir -p /etc/rsyslog.d/certs
sudo scp user@receiver:/etc/rsyslog.d/certs/ca-cert.pem /etc/rsyslog.d/certs/
sudo chown root:root /etc/rsyslog.d/certs/ca-cert.pem
sudo chmod 644 /etc/rsyslog.d/certs/ca-cert.pem
```

3. For mutual TLS, also copy the client certificate and key:

```bash
sudo scp user@receiver:/etc/rsyslog.d/certs/client-cert.pem /etc/rsyslog.d/certs/
sudo scp user@receiver:/etc/rsyslog.d/certs/client-key.pem /etc/rsyslog.d/certs/
sudo chown root:root /etc/rsyslog.d/certs/client-*.pem
sudo chmod 600 /etc/rsyslog.d/certs/client-key.pem
sudo chmod 644 /etc/rsyslog.d/certs/client-cert.pem
```

4. Verify rsyslog configuration:

```bash
sudo rsyslogd -N1
```

5. Restart rsyslog:

```bash
sudo systemctl restart rsyslog
```

6. Verify logs are being sent (check on receiver):

```bash
# On the receiver server
ls -la /var/log/remote/
# You should see directories for each client hostname
```

## Troubleshooting

### Test Connection to Syslog Server

```bash
# Test TCP connection
nc -zv logs.example.com 514

# Test TLS connection (requires openssl)
openssl s_client -connect logs.example.com:6514 -CAfile /etc/rsyslog.d/certs/ca-cert.pem
```

### Check Rsyslog Status

```bash
# Check if rsyslog is running
systemctl status rsyslog

# Check rsyslog logs
journalctl -u rsyslog -f

# Or check syslog directly
tail -f /var/log/syslog
```

### Verify Configuration

```bash
# Check if the rsyslog daemon can read the config
rsyslogd -N1 -f /etc/rsyslog.conf

# Check active rsyslog connections
ss -tan | grep 6514
```

### Certificate Issues

If you encounter certificate issues, check:

1. Certificate paths are correct
2. Certificates are readable by rsyslog
3. CA certificate format (PEM encoded)
4. Certificate expiration:

```bash
openssl x509 -in /etc/rsyslog.d/certs/ca-cert.pem -noout -dates
```

## Network Configuration

Make sure firewall rules allow outbound connections to the syslog server:

```bash
# UFW example
sudo ufw allow out to <receiver-ip> port 6514 proto tcp
```

## Notes

- The `@@` syntax means TCP with TLS support
- The `@` syntax means UDP (not recommended for TLS)
- `o` = only send once a failure occurs
- `bd` = backlog-no-discard - keep retrying to send
- `retry="5"` = retry 5 times before giving up
- Adjust the retry values based on your needs
