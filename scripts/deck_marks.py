"""PPT-specific emphasis vocabulary."""
from native_vectors import bounds

ICON_BY_TYPE=dict(statistic='person',claim='chat',process_step='arrow',comparison='document',
                  part_whole='box',timeline='calendar',definition='book',quote='chat',
                  example='bulb',cta='flag',logistics='location',source='document')


def title_rule(title, top, color):
    """One editable ink stroke directly below the measured title."""
    x = title['rect'][0]
    right = x + min(title['rect'][2] - x, title['fit']['width'])
    paths = [[[x, top], [right, top]]]
    return dict(id='title-rule', kind='path', paths=paths, rect=bounds(paths, 2),
                line=color, line_width=4, role='emphasis', rotation=0,
                anchor=title['id'], micro=True, vocabulary='underline')


def quote_screen(slide, x, y, color):
    """One editable spot-ink swatch that fades away from the quotation mark."""
    from glyphs import circle
    from native_vectors import native_path

    paths = [
        circle(x + col * 4.4 + (row % 2) * 2.2, y + row * 3.8,
               1.75 - col * .16, n=8)
        for row in range(6) for col in range(9)
    ]
    return native_path(slide, dict(id='quote-screen', paths=paths,
                                   rect=bounds(paths), fill=color, closed=True))


def venn(slide,c1,c2,r,theme,left_txt,right_txt,centre_txt):
    from riso_kit import oval, freeform, lens_points
    import textmetrics as tm
    import layout as lay
    import typefit as tf
    circles=[]
    for name,c,fill,alpha in (('left',c1,theme.inkA,32),('right',c2,theme.text,14)):
        sh=oval(slide,c[0]-r,c[1]-r,2*r,2*r,fill=fill,alpha=alpha,line=fill,lw=2)
        sh.name=f'venn-circle[{name}]'
        circles.append(lay.obb(sh))
    freeform(slide,lens_points(c1,c2,r,r),fill=theme.ink_deep,alpha=88)
    placements=(('left',left_txt,c1[0]-r*.5,r*.75,r*.70,theme.text,theme.f_body),
                ('right',right_txt,c2[0]+r*.5,r*.75,r*.70,theme.text,theme.f_body),
                ('centre',centre_txt,(c1[0]+c2[0])/2,r*.58,r*.55,theme.paper,theme.f_heading))
    for role,value,cx,w,h,color,family in placements:
        if not value:continue
        fitted=tf.fit(value,family,18,w,h,minimum=14,bold=role=='centre',role='venn '+role)
        shapes=tf.draw(slide,cx-w/2,c1[1]-fitted.height/2,w,fitted,theme,
                       alignment='c',color=color,role='venn-label')
        for sh in shapes:
            sh.name=f'venn-label[{role}]'
            required=circles if role=='centre' else [circles[0 if role=='left' else 1]]
            if not all(lay.ellipse_contains(circle,glyph) for circle in required for glyph in tm.glyph_rects(sh)):
                raise ValueError(f'venn {role}: measured glyphs do not fit the circle/intersection')
