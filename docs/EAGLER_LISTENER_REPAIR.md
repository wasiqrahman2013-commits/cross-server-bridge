 # NexelMC Eaglercraft listener repair

## Current diagnosis

The Cloudflare Worker accepts WSS from clients and forwards a plain HTTP WebSocket upgrade to the Minecraft listener at eu3.freegamehost.xyz:24835. Its upstream handshake currently fails before receiving HTTP 101.

The saved listener settings previously inspected showed dual_stack: true, enable_tls: false, and require_tls: true. That is an inconsistent TLS configuration: require_tls requires enable_tls to be enabled. It also conflicts with a TLS-terminating reverse proxy that forwards plain WebSocket traffic to the origin.

## Recommended EaglerXPaper listener settings behind the Cloudflare Worker

Keep the listener on the actual server port used by the EaglerXPaper plugin. EaglerXPaper documentation describes dual-stack operation on the main Paper port, with WebSocket requests sharing that port with Java TCP.

~~~yaml
dual_stack: true

tls_config:
  enable_tls: false
  require_tls: false
~~~

Do not enable forward_ip unless the Worker is also configured to send a secret forwarding header and the listener has the matching secret enabled. The current Worker sends X-Real-IP, but it does not send a forwarding secret; enabling forwarded IP without that protection would permit spoofing.

## Validation

1. In the FreeGameHost panel, back up plugins/EaglercraftXServer/listener.cfg and the latest log before editing.
2. Change only tls_config.require_tls from true to false, leaving enable_tls false and dual_stack true.
3. Restart once from the panel.
4. Check the latest log for listener bind errors.
5. Test the origin WebSocket handshake and then the public Worker WSS address.
6. Confirm Java TCP clients still connect to the same public server address.

## Known limitations

- The FreeGameHost owner confirmed that external API/SFTP management is unsupported; changes must be made through the host panel.
- The Worker does not prove WebSocket readiness with its TCP health check. A successful TCP connection is not a successful HTTP 101 handshake.
- The short Worker hostname should not be advertised as working until a real WebSocket client completes a handshake and joins.
- No production listener setting has been changed by this repository update.

## References

- EaglerXPaper installation and same-port dual-stack behavior: https://github.com/PlanetDogeCodes/EaglerXPaper
- EaglerXServer listener configuration reference: https://github.com/lax1dude/eaglerxserver/blob/main/CONFIG.md
