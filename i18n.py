"""UI localization (English and Czech) for Bang! Card Generator."""

LANGUAGES = [
    ("en", "English"),
    ("cs", "Čeština"),
]

TRANSLATIONS = {
    "en": {
        "app_title": "Bang! Card Generator",
        # Menu
        "menu_help": "Help",
        "menu_open_readme": "Open README",
        "menu_config": "Config",
        "menu_edit_config": "Edit config.py",
        "menu_reload_config": "Reload Config",
        "menu_language": "Language",
        # Sections
        "sec_type_suit": "Card Type & Suit",
        "sec_text_desc": "Text & Description",
        "sec_art_back": "Artwork & Card Back",
        "sec_event_opts": "Event Card Options",
        # Card types
        "type_action": "Action Card",
        "type_blue": "Blue Item Card",
        "type_green": "Green Item Card",
        "type_event": "Event Card (Black)",
        "type_char_3": "Character — 3 lives",
        "type_char_4": "Character — 4 lives",
        "type_char_5": "Character — 5 lives",
        "type_char_6": "Character — 6 lives",
        # Value & suit
        "chk_show_value_suit": "Show value & suit on card",
        "lbl_value": "Value:",
        "lbl_suit": "Suit:",
        "val_random": "Random",
        # Text & description
        "lbl_card_title": "Card Title",
        "lbl_subtitle": "Subtitle (optional)",
        "lbl_ability_title": "Ability / Passive Title (optional)",
        "lbl_author": "Author (optional)",
        "lbl_description": "Description",
        "tok_book": "Book",
        "tok_heal": "Heal",
        "tok_draw": "Draw",
        "tok_all": "All",
        "tok_range": "Range",
        "tip_range": "Tip: use {range:5} or {range:-1} for any range number.",
        "chk_live_updates": "Live text updates",
        "btn_update": "Update",
        # Artwork & back
        "lbl_artwork": "Card Artwork (.png, .jpg)",
        "btn_import_artwork": "Import Artwork",
        "btn_reset": "Reset",
        "empty_default": "Default",
        "lbl_expansion": "Expansion Symbol (top-right, optional)",
        "btn_import_symbol": "Import Symbol",
        "btn_clear": "Clear",
        "empty_none": "None",
        "chk_include_back": "Include card back in preview & export",
        # Event options
        "lbl_border_style": "Border Style",
        "style_painted_thick": "Painted wash (thick)",
        "style_barbed_wire": "Barbed wire",
        "style_painted_thin": "Painted wash (thin)",
        "style_stitched": "Stitched (base game)",
        "style_custom": "Custom border image",
        "btn_import_border": "Import Border PNG",
        "empty_no_custom_png": "No custom PNG",
        "lbl_border_color": "Border Color",
        "btn_pick_color": "Pick Color",
        "dlg_border_color": "Event border color",
        "lbl_back_image": "Custom Card Back Image (fills back panel)",
        "btn_import_back": "Import Back Image",
        "empty_default_back": "Default card back",
        # Footer & stage
        "btn_load_card": "Load Card (Ctrl+O)",
        "btn_export_card": "Export Card... (Ctrl+S)",
        "stage_preview": "Card Preview",
        "stage_tip": "Tip: Ctrl+V pastes a copied PNG file from Explorer",
        # Dialogs & messages
        "dlg_select_file": "Select a file",
        "ft_all_supported": "All supported files",
        "ft_png": "PNG files",
        "ft_jpg": "JPG files",
        "ft_all": "All files",
        "msg_exported_title": "Exported",
        "msg_exported_jpg": (
            "Saved. Only PNG exports keep the editable card data, "
            "so this file can't be loaded back for editing."
        ),
        "dlg_load_card": "Load card (PNG exported from this app)",
        "msg_load_title": "Load card",
        "msg_load_error": "Could not read that file:\n{exc}",
        "msg_load_no_meta": (
            "This image has no card data. Only PNGs exported from this app (after this feature "
            "was added) can be loaded. Re-export the card once to make it editable."
        ),
        "msg_paste_title": "Paste card",
        "msg_paste_no_meta": (
            "A pasted picture has no card data. Copy the exported PNG file itself "
            "(Ctrl+C on the file in Explorer), or use Load Card."
        ),
    },
    "cs": {
        "app_title": "Bang! Generátor karet",
        # Menu
        "menu_help": "Nápověda",
        "menu_open_readme": "Otevřít README",
        "menu_config": "Konfigurace",
        "menu_edit_config": "Upravit config.py",
        "menu_reload_config": "Znovu načíst konfiguraci",
        "menu_language": "Jazyk",
        # Sections
        "sec_type_suit": "Typ karty a barva",
        "sec_text_desc": "Text a popis",
        "sec_art_back": "Ilustrace a rub karty",
        "sec_event_opts": "Nastavení karty události",
        # Card types
        "type_action": "Akční karta",
        "type_blue": "Modrá karta",
        "type_green": "Zelená karta",
        "type_event": "Karta události (černá)",
        "type_char_3": "Postava — 3 životy",
        "type_char_4": "Postava — 4 životy",
        "type_char_5": "Postava — 5 životů",
        "type_char_6": "Postava — 6 životů",
        # Value & suit
        "chk_show_value_suit": "Zobrazit hodnotu a barvu na kartě",
        "lbl_value": "Hodnota:",
        "lbl_suit": "Barva:",
        "val_random": "Náhodná",
        # Text & description
        "lbl_card_title": "Název karty",
        "lbl_subtitle": "Podtitul (volitelné)",
        "lbl_ability_title": "Název schopnosti (volitelné)",
        "lbl_author": "Autor (volitelné)",
        "lbl_description": "Popis",
        "tok_book": "Kniha",
        "tok_heal": "Léčení",
        "tok_draw": "Dobírání",
        "tok_all": "Všichni",
        "tok_range": "Dostřel",
        "tip_range": "Tip: použijte {range:5} nebo {range:-1} pro libovolnou hodnotu dostřelu.",
        "chk_live_updates": "Živá aktualizace textu",
        "btn_update": "Aktualizovat",
        # Artwork & back
        "lbl_artwork": "Ilustrace karty (.png, .jpg)",
        "btn_import_artwork": "Nahrát ilustraci",
        "btn_reset": "Výchozí",
        "empty_default": "Výchozí",
        "lbl_expansion": "Ikona rozšíření (vpravo nahoře, volitelné)",
        "btn_import_symbol": "Nahrát ikonu",
        "btn_clear": "Vymazat",
        "empty_none": "Žádná",
        "chk_include_back": "Zahrnout rub karty v náhledu a exportu",
        # Event options
        "lbl_border_style": "Styl rámečku",
        "style_painted_thick": "Malovaný okraj (silný)",
        "style_barbed_wire": "Ostnatý drát",
        "style_painted_thin": "Malovaný okraj (tenký)",
        "style_stitched": "Prošívaný (základní hra)",
        "style_custom": "Vlastní obrázek rámečku",
        "btn_import_border": "Nahrát PNG rámečku",
        "empty_no_custom_png": "Žádné vlastní PNG",
        "lbl_border_color": "Barva rámečku",
        "btn_pick_color": "Vybrat barvu",
        "dlg_border_color": "Barva rámečku události",
        "lbl_back_image": "Vlastní obrázek rubu (vyplní vnitřní panel)",
        "btn_import_back": "Nahrát obrázek rubu",
        "empty_default_back": "Výchozí rub karty",
        # Footer & stage
        "btn_load_card": "Načíst kartu (Ctrl+O)",
        "btn_export_card": "Exportovat kartu... (Ctrl+S)",
        "stage_preview": "Náhled karty",
        "stage_tip": "Tip: Ctrl+V vloží zkopírovaný PNG soubor z Průzkumníka",
        # Dialogs & messages
        "dlg_select_file": "Vyberte soubor",
        "ft_all_supported": "Všechny podporované soubory",
        "ft_png": "PNG soubory",
        "ft_jpg": "JPG soubory",
        "ft_all": "Všechny soubory",
        "msg_exported_title": "Exportováno",
        "msg_exported_jpg": (
            "Uloženo. Pouze export do PNG uchovává editovatelná data karty, "
            "takže tento soubor nepůjde znovu načíst k úpravám."
        ),
        "dlg_load_card": "Načíst kartu (PNG exportované z této aplikace)",
        "msg_load_title": "Načíst kartu",
        "msg_load_error": "Soubor se nepodařilo přečíst:\n{exc}",
        "msg_load_no_meta": (
            "Tento obrázek neobsahuje data karty. Načíst lze pouze PNG soubory "
            "exportované z této aplikace. Pro umožnění úprav kartu jednou znovu exportujte."
        ),
        "msg_paste_title": "Vložit kartu",
        "msg_paste_no_meta": (
            "Vložený obrázek neobsahuje data karty. Zkopírujte samotný exportovaný PNG soubor "
            "(Ctrl+C na souboru v Průzkumníku), nebo použijte Načíst kartu."
        ),
    },
}


def normalize_lang(lang):
    code = (lang or "en").strip().lower()
    return code if code in TRANSLATIONS else "en"


def t(key, lang="en", **kwargs):
    table = TRANSLATIONS.get(normalize_lang(lang), TRANSLATIONS["en"])
    text = table.get(key, TRANSLATIONS["en"].get(key, key))
    return text.format(**kwargs) if kwargs else text
