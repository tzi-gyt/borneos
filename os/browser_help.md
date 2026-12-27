## Browser help
Type an address or words in the bar at the top. An address opens the site; words start a search **on this machine**, without sending anything.

| Key | Effect |
|---|---|
| Ctrl+L | type in the bar |
| Ctrl+R | reload |
| Backspace | previous page |
| Arrows, Space, Page Down | scroll |
| Escape | close and erase everything |

The shield at the right of the bar shows what was blocked and how the site proved its identity.

## Browser privacy
Nothing you do in the browser is written to the disk. Closing the window erases the history, the pages, the keys and the search index.

- **No cookies.** Sites offer some, Borne throws them away. You therefore cannot sign in to an account.
- **No JavaScript.** It is the first cause of tracking and hacking. Some sites will stay empty.
- **No content from another site without your consent.** Third-party images appear when you click.
- **Encrypted DNS** at Quad9, a Swiss foundation, never falling back to clear text. If a network blocks it, you can choose Cloudflare on the Shield page.
- **No previous page, language or machine revealed.** All Borne users look alike.
- **Tracking parameters removed** from addresses, such as utm_source, fbclid or gclid.

Limits: the site sees your IP address, and your internet provider sees the name of the site at the start of the connection, because TLS sends it in the clear (SNI). Hiding them takes a VPN or Tor, which Borne does not have.

## Browser security
- **HTTPS only**, over TLS 1.3. An http address is opened over https or not at all.
- **Certificates checked** against Mozilla's authorities: chain, dates, name, usage, signatures. There is no button to go ahead anyway.
- **The page engine is confined.** The Borne compiler proved that HTML, CSS and image parsing reach neither the network, nor the disk, nor raw memory.
- **No memory overflow possible** outside the small trusted zone.
- **Keys typed secret**: the compiler forbids a key from influencing a branch, a memory address or a display.
- **Private network protected**: a public name that points to a local machine is refused.
