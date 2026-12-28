# Tests

These open the website in a real browser and check that it works on phones, iPads (upright, sideways and split view), laptops and desktops, in light and dark themes. GitHub runs them on every push, in Chromium and in WebKit, the engine behind Safari.

| File | Checks |
| --- | --- |
| `test_layout.py` | Everything fits on 18 screen sizes; nothing overlaps or is cut off; turning an iPad keeps your place |
| `test_navigation.py` | Menus, links, addresses and the keyboard |
| `test_features.py` | Topic filter, Google Scholar pop-up, sponsor strip, printing |
| `test_accessibility.py` | WCAG 2.2 AA, plus the stricter AAA contrast; keyboard use, large text, reduced motion |
| `test_search.py` | Titles, descriptions, sitemap and ownership tags for search engines |

To run them yourself:

```
pip install -r tests/requirements.txt
playwright install chromium
pytest tests -n auto
```
