/* The only sites this can ever read. We read their terms on Dec 22, 2026. One with `warn` restricts tools like this one: the student is told
 * before anything is read, and decides. `all` is a script that reads their whole history, not only the page
 * in front of them, and `run` is its name.
 * To add one, read its terms, change src/smudge/data/sites.json, this list and the manifest. A test keeps the three the same. */
globalThis.SITES = [
  { name: '7Sage', host: '7sage.com', terms: 'https://7sage.com/pages/subscriptions-terms-of-service' },
  { name: 'Target Test Prep', host: 'targettestprep.com', terms: 'https://gre.targettestprep.com/terms' },
  { name: 'e-GMAT', host: 'e-gmat.com', terms: 'https://e-gmat.com/terms-and-conditions' },
  { name: 'LSAT Demon', host: 'lsatdemon.com', terms: 'https://lsatdemon.com/terms', all: 'demon.js', run: 'readDemon', warn: 'LSAT Demon’s terms forbid automated reading, so it could close your account. Your call.' },
  { name: 'GregMat', host: 'gregmat.com', terms: 'https://www.gregmat.com/privacy', all: 'gregmat.js', run: 'readGregmat', world: 'MAIN', warn: 'GregMat publishes no terms we could find, so we cannot say it allows this. It could close your account. Your call.' }
];
globalThis.siteOf = function (url) {
  try {
    var u = new URL(url);
    return u.protocol === 'https:' && SITES.find(function (s) { return u.hostname === s.host || u.hostname.endsWith('.' + s.host); }) || null;
  } catch (e) { return null; }
};
/* The app, on this computer only. Anything else is refused here, by the manifest and by the page's own rules. */
globalThis.appAt = function (typed) {
  try {
    var u = new URL(/^https?:/.test(typed) ? typed : 'http://' + typed);
    return u.protocol === 'http:' && (u.hostname === '127.0.0.1' || u.hostname === 'localhost') && !u.username ? u.origin : null;
  } catch (e) { return null; }
};
