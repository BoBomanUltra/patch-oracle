"""Small made-up pages with the same layouts as the real site, old and new."""

LISTING = """
<a href="/en-us/news/game-updates/valorant-patch-notes-13-01">13.01</a>
<a href="/en-us/news/game-updates/valorant-patch-notes-13-01">again</a>
<a href="/en-us/news/game-updates/valorant-patch-notes-2004">joke</a>
<a href="/en-us/news/dev/some-other-article">no</a>
"""

NEW_STYLE = """
<nav><ul><li>Menu item</li></ul></nav>
<h1>VALORANT Patch Notes 13.01</h1><time datetime="2026-07-14T13:00:00Z"></time>
<ul><li>A summary line about Yoru</li></ul>
<h1>ALL PLATFORMS</h1>
<h2>AGENTS UPDATES</h2>
<ul><li>Yoru<ul>
  <li><strong>Gatecrash</strong><ul><li>Duration increased from 15s&nbsp;&gt;&gt;&gt; 20s</li></ul></li>
</ul></li></ul>
<h2>BUG FIXES</h2>
<ul><li>Fixed a bug with <em>Sage</em>'s wall</li><li>ok</li></ul>
<h2>Related Articles</h2><ol><li>Another article entirely</li></ol>
"""

OLD_STYLE = """
<h1>VALORANT Patch Notes 1.5</h1><time datetime="2020-08-04T13:00:00Z"></time>
<h2>AGENT UPDATES</h2>
<h3>RAZE</h3><p>We think she is too strong, so here is a long explanation.</p>
<p><strong>Blast Pack</strong></p><ul><li>Damage decreased 75 >>> 50</li></ul>
<h3>JETT</h3><ul><li>Smoke lasts 7 seconds</li></ul>
"""

NO_SECTIONS = """
<h1>VALORANT Patch Notes 1.01</h1><time datetime="2020-06-09T13:00:00Z"></time>
<ul><li>Fixed the stairs on Ascent</li></ul>
"""

JOKE = """
<h1>VALORANT Patch Notes 2004</h1><time datetime="2023-04-01"></time>
<ul><li>Everything is pixels now</li></ul>
"""
