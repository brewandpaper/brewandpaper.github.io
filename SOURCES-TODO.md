# Sources that still need an exact address

`python build.py` writes this file from `content/guides/*.json`, so don't edit it by hand: change the source in its guide's file and build again.

The site doesn't launch until this list is empty. A test fails if `launched` is `true` in `site.json` while any source is still on it.

Nothing to do: every source has its exact address.
