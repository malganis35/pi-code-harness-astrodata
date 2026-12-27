---
name: html-artifact
description: Make a standalone HTML page (report, chart, table, diagram, mock-up) and open it in the browser. Use when the user asks for a page, a visual or a report to look at.
---

# HTML artifact

1. Write one file, `artifacts/<short-name>.html`, in the current project.
2. Make it stand alone: inline CSS and JavaScript, inline SVG for charts, no address on the web
   (no CDN, font, image or script from elsewhere). It must work with the network off.
3. Readable on a narrow screen and in a dark theme (`prefers-color-scheme`).
4. Put in it only what the user needs to see. Never a key, a password or the content of a secret
   file. Escape text that comes from data before putting it in the page.
5. Open it: `node <skill folder>/open.ts artifacts/<short-name>.html`, where `<skill folder>` is
   the absolute folder of this SKILL.md file, the one you have just read.
6. Tell the user the path of the file. If it did not open, ask them to open it.
