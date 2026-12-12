from ..schema import OPTIONS

STYLES=OPTIONS["style"].split()
ICONS=OPTIONS["icon_style"].split()[1:]
BOXES=OPTIONS["textbox_style"].split()[1:]
LAYOUTS=OPTIONS["layout"].split()[1:]
THEMES=dict(zip(STYLES,zip(
    "#F8FAFC #0B0F19 #FAF7F2 #FFFFFF #FFFDF9 #0F172A #F9FAFB #FFFBEB".split(),
    "ocean-aurora midnight-violet terracotta atlantic peach glacier carmine warm-amber".split(),
    "#2563EB #818CF8 #1E3A5F #D97706 #7C5CFF #38BDF8 #991B1B #18181B".split())))
