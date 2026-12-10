After some experimenting, I discovered that Claude Code can talk to the Canvas API with a regular user token. You only need to export the right ENV variables and tell CC to look for them. At that point pretty much any Canvas operation is possible, including sending out announcements, or doing the basic mechanics of stubbing out a quiz or assignment (and verifying that the settings are correct). It’s basically an NLP + API interpreter at that point.

Example:

```bash
CANVAS_TOKEN=abcde12345xyz
CANVAS_URL=https://canvas.its.virginia.edu
CANVAS_SITE_IDS=180945,180896
```

To create your own token, go to Canvas —> Account —> Settings —> New Access Token

```{code-cell} python
https://developerdocs.instructure.com/services/canvas 
```
