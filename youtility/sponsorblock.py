UNREMOVABLE = {"poi_highlight", "chapter"}
DEFAULT_CATEGORIES = ["sponsor", "selfpromo", "interaction"]


def sponsorblock_postprocessors(mode, categories):
    """Build yt-dlp postprocessors for SponsorBlock."""
    categories = set(categories)
    if mode == "remove":
        categories -= UNREMOVABLE
    if mode == "off" or not categories:
        return []

    postprocessors = [
        {"key": "SponsorBlock", "categories": categories, "when": "after_filter"},
        {
            "key": "ModifyChapters",
            "remove_sponsor_segments": categories if mode == "remove" else set(),
        },
        {"key": "FFmpegMetadata", "add_chapters": True, "add_metadata": False},
    ]
    return postprocessors
