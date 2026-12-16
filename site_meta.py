"""Description and share-card tags for the site's pages.

Every page on oregontennis.org gets a meta description and the same Open
Graph and Twitter card tags, so a shared link shows a title, a line of text
and the site's card image (public/og-card.png, 1200 x 630).
"""

from html import escape

SITE = 'https://oregontennis.org'
SITE_NAME = 'Oregon Tennis Power Index'
CARD = f'{SITE}/og-card.png'
CARD_ALT = 'Oregon Tennis Power Index: Oregon high school tennis rankings'


def social_tags(title, description, path):
    """Meta description, Open Graph and Twitter tags for one page.

    path is the page's address from the site root, such as "/" or
    "/weekly/week-6.html".
    """
    t = escape(title, quote=True)
    d = escape(description, quote=True)
    url = escape(SITE + path, quote=True)
    return '\n'.join([
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">',
        '<link rel="apple-touch-icon" href="/icons/site-touch-icon.png">',
        f'<meta name="description" content="{d}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{SITE_NAME}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:title" content="{t}">',
        f'<meta property="og:description" content="{d}">',
        f'<meta property="og:image" content="{CARD}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{escape(CARD_ALT, quote=True)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{t}">',
        f'<meta name="twitter:description" content="{d}">',
        f'<meta name="twitter:image" content="{CARD}">',
    ])
