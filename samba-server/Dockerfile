FROM ubuntu:22.04

# Install Samba and other dependencies
RUN apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y \
    samba \
    samba-common-bin \
    && rm -rf /var/lib/apt/lists/*

# Create /srv directory with open permissions
RUN mkdir -p /srv && \
    chmod 777 /srv

# Copy Samba configuration
COPY smb.conf /etc/samba/smb.conf

# Create startup script
RUN echo '#!/bin/bash\n\
# Start NetBIOS name service for network discovery\n\
service nmbd start\n\
# Start SMB/CIFS service\n\
service smbd start\n\
\n\
# Keep container running and show logs\n\
tail -f /var/log/samba/log.smbd /var/log/samba/log.nmbd' > /start-samba.sh && \
    chmod +x /start-samba.sh

EXPOSE 137/udp 138/udp 139 445

CMD ["/start-samba.sh"]
