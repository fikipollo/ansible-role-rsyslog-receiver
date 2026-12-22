# Example Rsyslog Client Configuration for TLS

Install `rsyslog-gnutls` on the client. Keep its existing local input modules;
do not load them again in the forwarding configuration.

## Trust the Receiver

For the role's default self-signed setup, copy the receiver certificate
`/etc/rsyslog.d/certs/rsyslog-cert.pem` to the client as
`/etc/rsyslog.d/certs/receiver-trust.pem`. For CA-issued receiver certificates,
put the issuing CA bundle there instead. The trust file must be readable by
rsyslog. Never copy the receiver's private key to clients.

Use the DNS name in the receiver certificate below (the role defaults to the
receiver's `ansible_fqdn`).

## TLS with Receiver Certificate Validation

Place this configuration in `/etc/rsyslog.d/50-remote-tls.conf`:

```text
global(DefaultNetstreamDriverCAFile="/etc/rsyslog.d/certs/receiver-trust.pem")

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

The default receiver setting
`rsyslog_receiver_allow_client_cert_validation: false` accepts encrypted
connections without authenticating clients. The client configuration above
still verifies the receiver certificate and hostname.

## Mutual TLS

On the receiver, set `rsyslog_receiver_allow_client_cert_validation: true` and
provide the CA that signed client certificates at `rsyslog_receiver_ca_file`.
The role does not generate that CA or client certificates.

On each client, install its own certificate and private key, readable by
rsyslog, then use this configuration **instead of** the previous example:

```text
global(
    DefaultNetstreamDriverCAFile="/etc/rsyslog.d/certs/receiver-trust.pem"
    DefaultNetstreamDriverCertFile="/etc/rsyslog.d/certs/client-cert.pem"
    DefaultNetstreamDriverKeyFile="/etc/rsyslog.d/certs/client-key.pem"
)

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

Protect private keys with mode `0600` and ownership allowing the rsyslog daemon
to read them. If a global TLS configuration already exists, merge these settings
there rather than defining the same parameters twice.

## Plain TCP (Optional, Unencrypted)

First enable the optional TCP input in the receiver template and redeploy.
Then use this on the client:

```text
*.* action(type="omfwd" target="logs.example.com" port="514" protocol="tcp")
```

Legacy `@@host:port` forwarding is plain TCP, not TLS by itself.

## Validate and Test

On both machines, validate before restarting:

```sh
sudo rsyslogd -N1
sudo systemctl restart rsyslog
```

On the client:

```sh
logger -t forwarding-test "forwarding-test-$(date +%s)"
```

On the receiver:

```sh
sudo ss -lntp | grep ':6514'
sudo journalctl -u rsyslog --since "15 minutes ago" --no-pager
sudo grep -R -F 'forwarding-test-' /var/log/remote
```

Allow inbound TCP port 6514 on the receiver firewall from intended clients.
If connections fail, check DNS names, certificate validity, trust bundles and
certificate/key read permissions.
