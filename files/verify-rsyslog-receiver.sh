#!/bin/bash
# Rsyslog Receiver Verification Script
# This script verifies the rsyslog receiver configuration

set -e

RECEIVER_PORT=${1:-6514}
LOG_DIR=${2:-/var/log/remote}

echo "=========================================="
echo "Rsyslog Receiver Verification"
echo "=========================================="

# Check if rsyslog is installed
echo ""
echo "[1] Checking rsyslog installation..."
if command -v rsyslog &> /dev/null; then
    echo "✓ rsyslog is installed"
    rsyslogd -version | head -1
else
    echo "✗ rsyslog is not installed"
    exit 1
fi

# Check if rsyslog is running
echo ""
echo "[2] Checking rsyslog service status..."
if systemctl is-active --quiet rsyslog; then
    echo "✓ rsyslog service is running"
else
    echo "✗ rsyslog service is not running"
    exit 1
fi

# Check rsyslog configuration syntax
echo ""
echo "[3] Verifying rsyslog configuration syntax..."
if rsyslogd -N1 2>/dev/null; then
    echo "✓ rsyslog configuration is valid"
else
    echo "✗ rsyslog configuration has errors"
    rsyslogd -N1
    exit 1
fi

# Check TLS certificate files
echo ""
echo "[4] Checking TLS certificate files..."
CERT_DIR="/etc/rsyslog.d/certs"
if [ -d "$CERT_DIR" ]; then
    echo "✓ Certificate directory exists: $CERT_DIR"
    
    if [ -f "$CERT_DIR/rsyslog-cert.pem" ]; then
        echo "✓ Server certificate exists"
        echo "  Validity:"
        openssl x509 -in "$CERT_DIR/rsyslog-cert.pem" -noout -dates
    else
        echo "✗ Server certificate not found"
    fi
    
    if [ -f "$CERT_DIR/rsyslog-key.pem" ]; then
        echo "✓ Server key exists"
    else
        echo "✗ Server key not found"
    fi
else
    echo "✗ Certificate directory does not exist: $CERT_DIR"
fi

# Check log directory
echo ""
echo "[5] Checking log directory..."
if [ -d "$LOG_DIR" ]; then
    echo "✓ Log directory exists: $LOG_DIR"
    echo "  Permissions:"
    ls -ld "$LOG_DIR"
    echo "  Current usage:"
    du -sh "$LOG_DIR" 2>/dev/null || echo "  (directory may be empty)"
else
    echo "✗ Log directory does not exist: $LOG_DIR"
fi

# Check listening ports
echo ""
echo "[6] Checking listening ports..."
if netstat -tlnp 2>/dev/null | grep -q ":$RECEIVER_PORT"; then
    echo "✓ rsyslog is listening on port $RECEIVER_PORT"
else
    echo "✗ rsyslog is not listening on port $RECEIVER_PORT"
fi

# Check required modules
echo ""
echo "[7] Checking loaded rsyslog modules..."
if grep -q "module(load=\"imtcp\"" /etc/rsyslog.d/30-rsyslog-receiver.conf; then
    echo "✓ imtcp module is configured"
else
    echo "✗ imtcp module is not configured"
fi

# Check for gtls support
echo ""
echo "[8] Checking for TLS/GTLS support..."
if rsyslog -version 2>&1 | grep -q "gtls"; then
    echo "✓ rsyslog compiled with GTLS support"
else
    echo "⚠ Warning: GTLS support may not be available"
fi

# Check rsyslog configuration includes receiver config
echo ""
echo "[9] Checking rsyslog configuration includes..."
if grep -q "30-rsyslog-receiver.conf" /etc/rsyslog.conf || [ -f "/etc/rsyslog.d/30-rsyslog-receiver.conf" ]; then
    echo "✓ Receiver configuration is included"
else
    echo "✗ Receiver configuration is not included"
fi

# Summary
echo ""
echo "=========================================="
echo "Verification Complete"
echo "=========================================="
echo ""
echo "To test connectivity from a client:"
echo "  openssl s_client -connect $(hostname -f):$RECEIVER_PORT -CAfile $CERT_DIR/ca-cert.pem"
echo ""
echo "To monitor incoming logs:"
echo "  tail -f $LOG_DIR/*/*/*.log"
echo ""
