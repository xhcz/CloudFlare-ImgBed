# Rebuilding the fork's frontend extensions

The pinned inputs are the **unmodified** files in `frontend-dist/` from MarSeventh/CloudFlare-ImgBed `c8fc6f15816cc3634bc5bdc17947a141c3c1e5f3`. Keep the upstream runtime, lazy chunks, CSS, and entry loader, plus this fork's `account/`, `account.html` and `account-review.html`. Use a clean review checkout, not a live asset directory.

From the repository root, with Python 3 and the repository's test dependencies installed:

```sh
python3 deploy/frontend/enable-accounts.py
python3 deploy/frontend/limit-previews.py
node_modules/.bin/mocha test/frontendAssets.test.js
```

Run **both** scripts in that order before serving the result. Step 1 adds navigation and automatic upload/chunk routing to the 783 upload chunk. Step 2 consumes its generated outputs, bounds image previews in 783 (history), 183 (dashboard), and 38 (public gallery), and preserves explicit opens, downloads and non-image media. The intermediate chunks stay available so the second step can be rerun independently. Generated names use the first eight hex characters of SHA-256; generated gzip files omit the original file name and use timestamp zero.

For a new upstream build, first resolve the base index to the upstream copy. Re-identify lazy chunks by their UI behavior, update both scripts' exact input names, markers and loader checks, then rerun both stages and the tests. Do not force a mismatched loader or copy older HTML over newer CSS/JS. Compare the generated and compressed assets, and check the entire diff. These scripts neither upload files nor deploy the Worker.
