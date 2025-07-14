# Samba File Server

A standalone Samba file server for **home networks** with completely **open access** - no passwords required!

## Features

- **🔓 Open Access**: No passwords - perfect for home networks
- **🔍 Auto-Discovery**: Appears as "MEDIASERVER" on your network  
- **📁 Simple Sharing**: Single `/srv` directory share
- **🌐 Cross-platform**: Works with Windows, macOS, and Linux
- **🐳 Docker-based**: Easy deployment and management

## Quick Start

```bash
# One command setup - creates /srv and deploys Samba
make setup

# Access your share (auto-discovered as "MEDIASERVER")
# Windows: Network Explorer → MEDIASERVER → srv
# macOS: Finder → Network → MEDIASERVER → srv  
# Linux: Browse Network → MEDIASERVER → srv
```

## Network Discovery

The server automatically appears as **"MEDIASERVER"** with full read/write access:

- **Windows**: File Explorer → Network → "MEDIASERVER" → "srv"
- **macOS**: Finder → Network → "MEDIASERVER" → "srv"
- **Linux**: File manager → Browse Network → "MEDIASERVER" → "srv"

Direct access: `smb://your-server-ip/srv`

## Available Commands

```bash
make setup        # Create /srv and deploy Samba
make prepare-host # Create /srv only  
make start        # Start Samba server
make stop         # Stop Samba server
make restart      # Restart Samba server
make logs         # Show logs
make status       # Show container status
make clean        # Stop and remove everything
make shares       # Show share info
make discovery    # Test network discovery
```

## Available Share

| Share | Path | Access | Description |
|-------|------|--------|-------------|
| `srv` | `/srv` | Full R/W | Complete access to /srv directory |

**Features:**
- ✅ No password required
- ✅ Full read/write access  
- ✅ Create/delete files and folders
- ✅ Works from any device on your network

## Configuration

- **Security**: Open access (perfect for home networks)
- **Permissions**: Full read/write (777)
- **Authentication**: None required
- **Discovery**: Automatic (appears as "MEDIASERVER")

The `/srv` directory is shared as a flat directory - you can organize it however you want!

## File Structure

```
samba-server/
├── docker-compose.yml    # Docker configuration
├── Dockerfile           # Container build
├── smb.conf            # Samba configuration  
├── Makefile            # Management commands
└── README.md           # This file
```
