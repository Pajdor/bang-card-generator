"""Card rendering: builds the print-ready card image with Pillow. No GUI code here."""
import random
import textwrap

from PIL import (
    Image,
    ImageDraw,
    ImageFont,
    ImageFilter,
    ImageTk,
)

import config


def generate_card(card_type, art, cardValue, cardSuit, title, subtitle, author, description, backCardFlag, expansionArt, return_pil):
    ### 1. SETUP - fonts, sizes, positions, paths
    fontTitle = ImageFont.truetype(config.FONTS["title"], config.FONT_SIZES["title"])
    fontSub = ImageFont.truetype(config.FONTS["subtitle"], config.FONT_SIZES["subtitle"])
    fontBody = ImageFont.truetype(config.FONTS["body"], config.FONT_SIZES["body"])
    valueSub = ImageFont.truetype(config.FONTS["subtitle"], config.FONT_SIZES["value"])
    fontAuthor = ImageFont.truetype(config.FONTS["subtitle"], config.FONT_SIZES["author"])
    cardWidth  = int(config.CARD_WIDTH_MM * config.DPI / 25.4)
    cardHeight = int(config.CARD_HEIGHT_MM * config.DPI / 25.4)
    titlePosition = (cardWidth // 2, int(0.12 * cardHeight))
    subtitlePosition = (cardWidth / 2, int(0.175 * cardHeight))
    valueSuitPosition = (int(0.11 * cardWidth), int(0.94 * cardHeight))
    authorPosition = (int(0.87 * cardWidth), int(0.92 * cardHeight))
    subtitleFlag = bool(subtitle)
    authorFlag = bool(author)

    if card_type in [0, 1, 2]:
        cardValueSuitFlag = True
        if subtitleFlag:
            art_x, art_y = int(0.17 * cardWidth), int(0.20 * cardHeight)
        else:
            art_x, art_y = int(0.17 * cardWidth), int(0.175 * cardHeight)
    else:
        cardValueSuitFlag = False
        if subtitleFlag:
            art_x, art_y = int(0.2 * cardWidth), int(0.20 * cardHeight)
        else:
            art_x, art_y = int(0.2 * cardWidth), int(0.175 * cardHeight)
    
    expArt_x, expArt_y = int(0.79 * cardWidth), int(0.021 * cardHeight)
    expansionArtSize = (int(0.15 * cardWidth), int(0.15 * cardWidth))
    artSize = (cardWidth - 2 * art_x, cardWidth - 2 * art_x)
    textStart_y= int(art_y + artSize[0] + 0.02 * cardHeight)
    textWidthPixels = cardWidth - (2 * art_x)

    ### 2. CREATE FACE CARD
    # Import template
    faceCard = Image.open(config.TEMPLATES[card_type]).convert("RGBA")
    faceCard = faceCard.resize((cardWidth, cardHeight), Image.LANCZOS)
    draw = ImageDraw.Draw(faceCard)

    # Add title
    draw.text(titlePosition, title, fill=config.TEXT_COLOR["title"], font=fontTitle, anchor="mm")

    # Add subtitle if provided
    if subtitleFlag:
        draw.text(subtitlePosition, subtitle.upper(), fill=config.TEXT_COLOR["subtitle"], font=fontSub, anchor="mm")

    # Add author if provided
    if authorFlag:
        draw.text(authorPosition, author.upper(), fill=config.TEXT_COLOR["author"], font=fontAuthor, anchor="rm")

    # Add artwork    
    artImg = Image.open(art).convert("RGBA")
    artImg = artImg.resize(artSize, Image.LANCZOS)

    # Add vignette (if enabled in config file)
    if config.VIGNETTE_FLAG:
        white_bg = Image.new("RGBA", artImg.size, config.VIGNETTE_COLOR)
        mask = Image.new("L", artImg.size, 255)
        draw_mask = ImageDraw.Draw(mask)
        draw_mask.rectangle(
            [config.VIGNETTE_MARGIN, config.VIGNETTE_MARGIN, artSize[0] - config.VIGNETTE_MARGIN, artSize[1] - config.VIGNETTE_MARGIN],
            fill=0
        )
        mask = mask.filter(ImageFilter.GaussianBlur(radius=30))
        artImg = Image.composite(white_bg, artImg, mask)
    faceCard.paste(artImg, (int(art_x), int(art_y)), artImg)

    # Add expansion art if provided
    if expansionArt:
        expArtImg = Image.open(expansionArt).convert("RGBA")
        expArtImg = expArtImg.resize((expansionArtSize), Image.LANCZOS)
        faceCard.paste(expArtImg, (expArt_x, expArt_y), expArtImg)


    # Add card value and suit (if applicable)
    if cardValueSuitFlag:
        if cardValue == "Random":
            cardValue = random.choice(["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"])
        if cardValue == "10":
            modificator = 14
        else:
            modificator = 8

        # Paste suit image next to value
        suitImg = Image.open(config.SUITS[cardSuit]).convert("RGBA")
        suitImg = suitImg.resize((int(config.FONT_SIZES["value"]/1.3), int(config.FONT_SIZES["value"]/1.3)), Image.LANCZOS)
        faceCard.paste(suitImg, 
                       (int(valueSuitPosition[0] + fontSub.getlength(cardValue) / 2 + modificator), int(valueSuitPosition[1] - config.FONT_SIZES["value"] / 2)),
                       mask=suitImg
                       )

        # Draw outline for value text
        for adj_x in range(-config.VALUE_OUTLINE_WIDTH, config.VALUE_OUTLINE_WIDTH + 1):
            for adj_y in range(-config.VALUE_OUTLINE_WIDTH, config.VALUE_OUTLINE_WIDTH + 1):
                if adj_x != 0 or adj_y != 0:
                    draw.text((valueSuitPosition[0] + adj_x, valueSuitPosition[1] + adj_y), 
                    cardValue.upper(), fill=(255, 255, 255, 255), font=valueSub, anchor="mm")

        # Add value text
        draw.text(valueSuitPosition, cardValue.upper(), fill=config.TEXT_COLOR["value"], font=valueSub, anchor="mm")
    
    ## Add border
    borderImg = Image.open(config.BORDER_PATH).convert("RGBA")
    borderImg = borderImg.resize((cardWidth, cardHeight), Image.LANCZOS)
    faceCard.paste(borderImg, (0,0), mask=borderImg)
    ## Add description text

    # Guess max chars per line based on average character width
    avgCharWidth = fontBody.getlength("x")
    max_chars = int(textWidthPixels / avgCharWidth)
    current_y = textStart_y
    lineHeight = fontBody.getbbox("Ay")[3] + 3
    
    # Add description with word wrapping
    paragraphs = description.splitlines()

    for para in paragraphs:
        if para.strip() == "":
            # Empty line → vertical spacing
            current_y += lineHeight
            continue

        wrapped_lines = textwrap.wrap(para, width=max_chars)

        for line in wrapped_lines:
            line_w = fontBody.getlength(line)
            line_x = (cardWidth - line_w) / 2
            draw.text((line_x, current_y), line, font=fontBody, fill=config.TEXT_COLOR["body"])
            current_y += lineHeight

    ### 3. CREATE BACK CARD (if requested)
    if backCardFlag:
        if cardValueSuitFlag:
            backCard = Image.open(config.BACK_PLAYING_PATH).convert("RGBA")
        else:
            backCard = Image.open(config.BACK_CHARACTER_PATH).convert("RGBA")
        backCard = backCard.resize((cardWidth, cardHeight), Image.LANCZOS)
        backCard.paste(borderImg, (0,0), mask=borderImg)
        
        combinedCard = Image.new("RGBA", (cardWidth * 2, cardHeight), (255, 255, 255, 255))
        combinedCard.paste(faceCard, (0, 0), mask=faceCard)
        combinedCard.paste(backCard, (cardWidth, 0), mask=backCard)
    else:
        combinedCard = Image.new("RGBA", (cardWidth, cardHeight), (255, 255, 255, 255))
        combinedCard.paste(faceCard, (0, 0), mask=faceCard)

    ### 4. RETURN RESULT
    # Convert RGBA to RGB for PhotoImage compatibility
    if combinedCard.mode == 'RGBA':
        combinedCard = combinedCard.convert('RGB')
    if return_pil:
        return combinedCard
    return ImageTk.PhotoImage(combinedCard)  # needs a running Tk root
