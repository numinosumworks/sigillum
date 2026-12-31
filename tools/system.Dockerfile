# A small Debian or Ubuntu that runs systemd, for tests/install.py.
ARG BASE
FROM $BASE
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends \
    systemd systemd-sysv dbus ca-certificates curl openssl python3 procps iproute2 passwd > /dev/null
CMD ["/sbin/init"]
