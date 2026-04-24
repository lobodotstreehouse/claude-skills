# whatsapp-help-scrape

Fetch and extract the clean text of an article on `faq.whatsapp.com` so it can be used as a **reference** when writing original help-center content. Do NOT reproduce WhatsApp's prose verbatim — the purpose of this tool is to let you cite the canonical source and write your own version.

## Usage

```bash
# Fetch a specific article
python3 scrape.py https://faq.whatsapp.com/1150261202542208 --pretty

# Find relevant URLs first
python3 scrape.py --search "install whatsapp iphone"
```

Output is a JSON bundle of `{title, headings, paragraphs, list_items, source_last_checked}`. Use this as input to your own writing pass; the resulting article in your help center should be original prose with a link back to the source.

## Why original prose, not paraphrase
Copying or lightly rewriting WhatsApp's help text risks copyright issues. Use scrape output to confirm current step count, UI labels, and required settings; then write fresh copy in your brand voice.
