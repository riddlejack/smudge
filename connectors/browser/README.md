# Results reader (browser extension)

Optional. It brings your results from a prep site into the app without copying and pasting.

Chrome or Edge: open `chrome://extensions`, turn on Developer mode, press Load unpacked, choose this folder. Then copy the key from Sources in the app.

**The page you are looking at:** 7Sage, Target Test Prep and e-GMAT. We read their terms and found no limit on a student's own tools. It has never been tried with a real account on any of them.

- It reads a page when you press Read, never before.
- It takes tables and lists. It skips what you type, menus, hidden parts, and any text over 80 characters, so questions stay behind. `reader.js` is the same file the app uses to read what you paste.
- It never clicks, answers or opens anything on the site.

**Your whole history:** LSAT Demon and GregMat. Know the risk first:

- LSAT Demon's terms forbid automated reading. GregMat publishes no terms we could find. Either could close your account. It is your call, and the extension says so before you press anything.
- Open the site in a tab where you are signed in and press Read all my results. It asks the site for your sessions one at a time, with a pause between, so a long history takes several minutes.
- It only reads. It never answers, finishes, resets or changes anything there, and it stops at once if the site says no.
- It takes each answer, the right answer, the topic, the time and the date. The questions are dropped in your browser.
- `demon.js` and `gregmat.js` were checked against two students' saved histories, not yet on the live sites.

Both ways:

- It cannot see a site until you switch it on, and it cannot ask for any site but those five.
- There is no background program. You see every row before you send it, it goes only to the app on this computer, and nothing counts until you save it there.
- It never reads cookies or asks for a password. GregMat's page holds a key that proves you are signed in. The reader uses it to ask GregMat, keeps it nowhere, and does not send it to the app.
