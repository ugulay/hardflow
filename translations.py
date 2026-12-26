# UI localization for Hardflow.
#
# Blender translates interface strings through bpy.app.translations: an add-on
# registers a catalog `{locale: {(context, english): translated}}` and, when the
# user sets Blender's language and enables "Translate > Interface", every matching
# `layout.label`/operator label is shown translated. We register a Turkish (tr_TR)
# catalog here; adding another language is just another top-level dict entry.
#
# Layer rule: this is a thin bpy-only shim (no core, no gpu/blf); it is wired into
# __init__.register()/unregister() next to the other non-class registrations.
#
# Note the msgctxt is "*" (the default catch-all) for panel/menu text. That means
# a common word like "Cut" is translated wherever it appears while Turkish is
# active -- the accepted trade-off for add-on i18n, and only in effect when the
# user opts into a translated interface.
import bpy

# English source -> Turkish: every label, tooltip and HUD text the add-on shows.
# `python tools/ui_strings.py` lists what is missing; tests/test_core.py fails on it.
_TR = {
    # --- N-panel section headers ---
    "Build": "İnşa",
    "Edit": "Düzenle",
    "Curves": "Eğriler",
    "Display & Mesh": "Görünüm & Mesh",
    "Help & Shortcuts": "Yardım & Kısayollar",
    "Snapping & Settings": "Yakalama & Ayarlar",
    "Cutter Options": "Kesici Seçenekleri",
    "Modifier Stack": "Değiştirici Yığını",
    "Cutters": "Kesiciler",
    "Corner Radius": "Köşe Yarıçapı",
    "Rebuild From Parameters": "Parametrelerden Yeniden Kur",
    "Surface From Curves": "Eğrilerden Yüzey",
    "Two Rails": "İki Ray",
    "Gizmos": "Gizmolar",
    "Quick Start": "Hızlı Başlangıç",
    "Shape": "Şekil",
    "Mode": "Mod",
    "Sketch face": "Yüz Çiz",

    # --- Boolean draw modes ---
    "Cut": "Kes",
    "Slice": "Dilimle",
    "Make": "Birleştir",
    "Intersect": "Kesişim",
    "Join": "Ekle",
    "Knife": "Bıçak",

    # --- draw shapes ---
    "Box": "Kutu",
    "Circle": "Daire",
    "N-gon": "Çokgen",
    "Polygon": "Çokgen",
    "Rectangle": "Dikdörtgen",
    "Slot": "Yuva",
    "Star": "Yıldız",
    "Arc": "Yay",
    "Vent": "Menfez",

    # --- hero / edit tools ---
    "Push/Pull": "İt/Çek",
    "Offset": "Ofset",
    "Edge Bevel": "Kenar Pahı",
    "Loop Cut": "Döngü Kesme",
    "Smart Sharpen": "Akıllı Keskinleştir",
    "Fix Shading": "Gölgelemeyi Düzelt",
    "Sort Stack": "Yığını Sırala",
    "Extract Cutter": "Kesici Çıkar",
    "Panel Line": "Panel Çizgisi",
    "Groove": "Oluk",
    "Bead": "Kaynak Dikişi",
    "Radial": "Radyal",

    # --- curves ---
    "Pipe": "Boru",
    "Rect": "Dikdörtgen",
    "Custom": "Özel",
    "Cable": "Kablo",
    "Sweep": "Süpürme",

    # --- build primitives ---
    "Cube": "Küp",
    "Plane": "Düzlem",
    "Cylinder": "Silindir",
    "Cone": "Koni",
    "Sphere": "Küre",
    "Tube": "Tüp",
    "Grid": "Izgara",
    "Guide": "Kılavuz",
    "Loft": "Loft",

    # --- display & mesh ---
    "Wire": "Tel",
    "Sharp": "Keskin",
    "Random Colors": "Rastgele Renkler",
    "Copy Mat": "Materyal Kopyala",

    # --- common actions ---
    "Apply Cutters": "Kesicileri Uygula",
    "Boolean (Selected)": "Boolean (Seçili)",
    "Recalculate Normals": "Normalleri Yeniden Hesapla",
    "Cutter Scroll": "Kesici Kaydır",

    # --- snap toggle row ---
    "Vertex": "Köşe",
    "Surface": "Yüzey",

    # --- keymaps.py ---
    "Shortcuts could not load (no keyconfig)": "Kısayollar yüklenemedi (tuş ayarı yok)",

    # --- preferences.py ---
    "Show Quick Start": "Hızlı Başlangıcı Göster",
    "Show the Quick Start card at the top of the Hardflow N-panel":
        "Hardflow panelinin üstünde Hızlı Başlangıç kartını göster",
    "Grid Snap": "Izgaraya Yakala",
    "Lock drawing points to the grid": "Çizim noktalarını ızgaraya kilitle",
    "Grid Size (px)": "Izgara Boyutu (px)",
    "Old screen-space grid spacing (legacy, unused)":
        "Eski ekran tabanlı ızgara aralığı (artık kullanılmıyor)",
    "Grid Size (m)": "Izgara Boyutu (m)",
    "World-scale grid spacing (meters); consistent on the projection plane, "
    "camera-independent snap":
        "Gerçek ölçekte ızgara aralığı (metre); kameradan bağımsız olarak çizim "
        "düzleminde sabittir",
    "Vertex/Edge Snap": "Köşe/Kenar Yakalama",
    "Lock the drawing point to an existing geometry's vertex/edge/midpoint "
    "(overrides the grid)":
        "Çizim noktasını var olan bir köşeye, kenara ya da orta noktaya kilitle "
        "(ızgaradan önce gelir)",
    "Surface/Face Snap": "Yüzeye Yakala",
    "Stick drawing/anchor points to the face under the cursor; the ADD tool can also "
    "align its whole cut plane to that face (Surface plane mode)":
        "Çizim noktalarını imlecin altındaki yüze oturt",
    "Default Plane": "Varsayılan Düzlem",
    "Projection/construction plane the Draw tool starts on; save the live plane as "
    "the default with S while drawing":
        "Çiz aracının başladığı düzlem; çizerken Ctrl+S o anki düzlemi varsayılan yapar",
    "Snap Target": "Yakalama Hedefi",
    "Which geometry vertex/edge/surface snapping considers":
        "Köşe, kenar ve yüzey yakalamanın hangi geometriye bakacağı",
    "Snap Distance (px)": "Yakalama Mesafesi (px)",
    "Screen-space capture radius for geometry snap":
        "Geometri yakalamanın ekrandaki yarıçapı",
    "Angle Step (deg)": "Açı Adımı (derece)",
    "Angle step the drawing direction locks to while Shift is held":
        "Shift basılıyken çizim yönünün kilitlendiği açı adımı",
    "Pipe Radius (m)": "Boru Yarıçapı (m)",
    "Round cross-section radius of the pipe tool": "Boru aracının kesit yarıçapı",
    "Pipe/Cable Clearance (m)": "Boru/Kablo Boşluğu (m)",
    "Extra gap between the tube's OUTER surface and the model surface. The tube is "
    "always lifted by its own radius first (so it rests on the surface, never sinks "
    "in); this adds a further clearance on top. Live-adjust with Ctrl+Wheel":
        "Borunun dış yüzü ile model yüzeyi arasındaki ek boşluk. Boru zaten kendi "
        "yarıçapı kadar kaldırılır, bu değer onun üstüne eklenir. Ctrl+Tekerlek ile "
        "canlı ayarlanır",
    "Pipe Follows Surface": "Boru Yüzeyi İzlesin",
    "Drape the pipe over the model: each span is re-sampled and snapped onto the "
    "nearest surface so the tube hugs contours and wraps edges instead of cutting "
    "straight through. Toggle live with F (pipe only; the cable always hangs free)":
        "Boruyu modelin üstüne ser: her aralık yeniden örneklenip en yakın yüzeye "
        "oturtulur, boru düz geçmek yerine kıvrımları izler. F ile canlı açılır "
        "(yalnız boru; kablo hep serbest sarkar)",
    "Pipe Profile": "Boru Kesiti",
    "Cross-section of the pipe tool; SQUARE/RECT sweep a mesh tube, ROUND uses a "
    "curve bevel. Cycle live with P":
        "Boru aracının kesiti; kare ve dikdörtgen bir mesh boru üretir, yuvarlak "
        "eğri pahı kullanır. P ile canlı değişir",
    "Pipe Follow Segments": "Boru İzleme Bölümleri",
    "Sub-divisions per span when draping the pipe over a surface; more = tighter "
    "contour following, slightly slower":
        "Boru yüzeye serilirken aralık başına bölüm; fazlası kıvrımları daha sıkı "
        "izler, biraz yavaşlatır",
    "Smooth Path": "Yumuşak Yol",
    "Interpolate the pipe/sweep path through the placed anchors with a smooth spline "
    "(centripetal Catmull-Rom) instead of straight segments; with a ROUND profile "
    "and Follow off the result is an editable auto-handle Bezier curve. Toggle live "
    "with C while drawing":
        "Yolu noktalar arasında düz çizgi yerine yumuşak bir eğriyle geçir. Yuvarlak "
        "kesitte ve izleme kapalıyken sonuç düzenlenebilir bir Bezier eğrisidir. "
        "Çizerken C ile açılır",
    "Cable Radius (m)": "Kablo Yarıçapı (m)",
    "Round cross-section radius of the cable/rope tool":
        "Kablo/halat aracının kesit yarıçapı",
    "Cable Sag (m)": "Kablo Sarkması (m)",
    "How far the cable droops at mid-span under gravity; 0 is a straight line. "
    "Live-adjust with Shift+Wheel":
        "Kablonun orta noktada ne kadar sarktığı; 0 düz çizgidir. Shift+Tekerlek ile "
        "canlı ayarlanır",
    "Cable Segments": "Kablo Bölümleri",
    "Sub-divisions per cable span; more = smoother sag":
        "Kablo aralığı başına bölüm; fazlası daha yumuşak sarkar",
    "Cable Gravity Settle": "Kabloyu Yerçekimiyle Bırak",
    "Hang the cable by relaxing a pinned particle chain under gravity "
    "(position-based physics) instead of the analytic sag -- the rope drapes over "
    "obstacles and rests on scene geometry. Toggle live with G while drawing":
        "Kabloyu hesaplanmış bir eğri yerine yerçekimi altında asılı bir zincir gibi "
        "bırak: engellerin üstüne serilir, sahneye oturur. Çizerken G ile açılır",
    "Cable Slack": "Kablo Bolluğu",
    "Extra rope length for the gravity settle, as a multiple of the straight span "
    "(1.0 = taut, 1.15 = 15% extra). Live-adjust with Shift+Wheel while gravity is "
    "on":
        "Yerçekimi için ek halat boyu, düz mesafenin katı olarak (1,0 = gergin, 1,15 "
        "= %15 fazla). Yerçekimi açıkken Shift+Tekerlek ile ayarlanır",
    "Cable Scene Collision": "Kablo Sahneye Çarpsın",
    "Let the gravity-settled cable collide with (rest on) the visible scene meshes; "
    "turn off in heavy scenes if the live preview gets slow":
        "Yerçekimiyle bırakılan kablo görünen meshlerin üstünde dursun; önizleme "
        "yavaşlarsa ağır sahnelerde kapatın",
    "N-gon Sides": "Düzgün Çokgen Kenarı",
    "Default side count for the N-gon draw shape; adjust live with [ and ] while "
    "drawing":
        "Düzgün çokgenin varsayılan kenar sayısı; çizerken [ ve ] ile değişir",
    "Construction Grid Extent (m)": "Yapı Izgarası Boyu (m)",
    "Half-size of the construction grid object added by the Build tools; the grid "
    "spans +/- this on both axes (spacing follows Grid Size)":
        "İnşa araçlarının eklediği ızgaranın yarı boyu; her iki eksende bu kadar "
        "uzanır (aralığı Izgara Boyutu belirler)",
    "Decal Size (m)": "Decal Boyutu (m)",
    "Default size of a placed decal; adjust live with the wheel":
        "Yerleştirilen decal'ın varsayılan boyutu; tekerlekle canlı ayarlanır",
    "Decal Offset (m)": "Decal Yüksekliği (m)",
    "How far the decal hovers above the surface (avoids z-fighting); shrinkwrap "
    "ABOVE_SURFACE distance. 0 = auto (scaled to the target's size)":
        "Decal'ın yüzeyden ne kadar yukarıda durduğu (titremeyi önler). 0 = otomatik "
        "(hedefin boyutuna göre)",
    "Decal Resolution": "Decal Çözünürlüğü",
    "Grid cells per axis of a placed decal. 1 is a flat quad; higher lets the "
    "shrinkwrap bend the decal to curved / multi-face surfaces instead of clipping "
    "through them":
        "Decal'ın eksen başına hücre sayısı. 1 düz bir karedir; fazlası eğri ya da "
        "çok yüzlü yüzeylere kıvrılmasını sağlar",
    "Parallax Occlusion": "Parallax Derinliği (POM)",
    "Give image decals true, view-dependent depth: a Parallax Occlusion Mapping "
    "shader shifts the sampled UV along the camera vector using the image's "
    "luminance as a height map, so panel lines recess and rivets self-occlude at "
    "grazing angles instead of reading as a flat sticker":
        "Görsel decal'lara bakışa göre değişen gerçek derinlik ver: görselin "
        "parlaklığı yükseklik haritası olur, panel çizgileri gömülür, perçinler "
        "yatık açıda kendini örter",
    "Parallax Depth": "Parallax Miktarı",
    "Apparent recess depth of the parallax effect, in UV units. Larger looks deeper "
    "but exaggerates the swim at extreme grazing angles":
        "Parallax etkisinin görünen derinliği, UV biriminde. Fazlası derin görünür "
        "ama çok yatık açılarda kaymayı artırır",
    "Parallax Layers": "Parallax Katmanları",
    "Ray-march steps of the parallax shader. More layers are smoother at grazing "
    "angles but build a heavier node graph":
        "Parallax gölgelendiricisinin adım sayısı. Fazlası yatık açıda daha "
        "yumuşaktır, düğüm ağını ağırlaştırır",
    "Height Map": "Yükseklik Haritası",
    "Name of a loaded grayscale image to drive image-decal depth (Parallax + Relief) "
    "independently of the color image -- the dedicated height-map channel. Blank = "
    "use the color image's own luminance as the height field":
        "Görsel decal derinliğini renk görselinden bağımsız süren, yüklü bir gri "
        "görselin adı. Boş = renk görselinin kendi parlaklığı",
    "Invert Height": "Yüksekliği Ters Çevir",
    "Flip the height convention: by default a BRIGHT texel is the flush outer "
    "surface and a DARK texel is the deepest recess; enable for height maps authored "
    "the other way (bright = deep)":
        "Varsayılan: açık renk yüzey, koyu renk en derin yer. Tersine hazırlanmış "
        "haritalarda açın (açık = derin)",
    "Relief (Bump)": "Kabartma (Bump)",
    "Normal-relief strength driven by the height map: adds real shaded depth to "
    "image decals (works with or combined with Parallax Occlusion). 0 = off (flat "
    "shading)":
        "Yükseklik haritasının verdiği kabartma gücü; görsel decal'lara gölgeli "
        "derinlik katar, Parallax ile birlikte çalışır. 0 = kapalı",
    "Decal Normal Transfer": "Decal Normal Aktarımı",
    "Add a Data Transfer modifier so a placed decal borrows the target's surface "
    "normals and shades as part of the curved surface, instead of catching its own "
    "flat lighting":
        "Decal hedefin yüzey normallerini alsın ve eğri yüzeyin parçası gibi "
        "gölgelensin",
    "Bake Resolution": "Bake Çözünürlüğü",
    "Resolution (px) of the image when baking a decal into the target's texture map":
        "Decal hedefin dokusuna bake edilirken görselin çözünürlüğü (px)",
    "Decal Library": "Decal Kitaplığı",
    "Folder scanned for decal images (PNG/JPG/TGA...); shown as an icon grid in the "
    "N-panel 'Decal Library' section":
        "Decal görselleri için taranan klasör (PNG/JPG/TGA...); Decal Kitaplığı "
        "bölümünde simge ızgarası olarak görünür",
    "Atlas Max Width": "Atlas En Fazla Genişlik",
    "Maximum width (px) when packing image decals into a single atlas texture; the "
    "atlas height grows to fit":
        "Decal'lar tek dokuya paketlenirken en fazla genişlik (px); yükseklik sığana "
        "kadar büyür",
    "Target Texel Density": "Hedef Doku Yoğunluğu",
    "Texels per metre the Game-Ready audit measures against. 512 px/m is a common "
    "character/prop standard; set 0 to report the measured density without judging "
    "it":
        "Oyuna Hazır denetiminin ölçü aldığı metre başına piksel. 512 px/m karakter "
        "ve eşyada yaygındır; 0 yalnızca ölçer, değerlendirmez",
    "Assumed Texture Size": "Varsayılan Doku Boyutu",
    "Texture resolution used for the texel-density figure when the object has no "
    "image texture yet; when it does, the audit measures against that image instead":
        "Nesnenin henüz görsel dokusu yokken yoğunluk hesabında kullanılan "
        "çözünürlük; dokusu varsa o ölçülür",
    "Register Bundled Asset Library": "Gelen Kitaplığı Kaydet",
    "Add Hardflow's bundled library to Blender's asset libraries, so the shipped "
    "decals and INSERTs appear in the viewport Asset Shelf (View > Asset Shelf) and "
    "the Asset Browser. Turn off to keep your File Paths untouched":
        "Hardflow'un hazır kitaplığını Blender'ın varlık kitaplıklarına ekle; "
        "decal'lar ve INSERT'ler Varlık Rafında ve Varlık Tarayıcısında görünür. "
        "Dosya yollarınıza dokunulmasın isterseniz kapatın",
    "Asset Library": "Varlık Kitaplığı",
    "Folder scanned for .blend kit parts (INSERTs); shown as a grid in the N-panel "
    "'Asset Library' section":
        ".blend parçaları (INSERT) için taranan klasör; Varlık Kitaplığı bölümünde "
        "ızgara olarak görünür",
    "Asset as Cutter": "Varlık Kesici Olsun",
    "Placed kit parts become boolean cutters on the surface object instead of plain "
    "decorations (boolean cutter INSERTs)":
        "Yerleştirilen parçalar süs yerine yüzey nesnesinde boolean kesici olur",
    "Asset Boolean": "Varlık Boolean'ı",
    "Boolean used when an asset is placed as a cutter":
        "Varlık kesici olarak yerleştirildiğinde kullanılan boolean",
    "Auto Scale": "Otomatik Ölçek",
    "Scale the INSERT to a fraction of the target's local feature size on the first "
    "surface hit (smart scale)":
        "INSERT'i ilk yüzey temasında hedefin yerel boyutuna göre ölçekle",
    "Fit Fraction": "Sığdırma Oranı",
    "Auto-scale target: the INSERT's largest side becomes this fraction of the "
    "target's smallest dimension":
        "Otomatik ölçek hedefi: INSERT'in en uzun kenarı hedefin en kısa ölçüsünün "
        "bu kadarı olur",
    "Insert Grid Snap": "Insert Izgarasına Yakala",
    "Snap INSERT placement to a world grid or to existing insert anchors, for clean "
    "repeated arrays (grid / anchor snapping)":
        "INSERT yerleşimini dünya ızgarasına ya da var olan insert noktalarına "
        "yakala, düzenli diziler için",
    "Insert Grid Spacing (m)": "Insert Izgara Aralığı (m)",
    "World grid spacing for insert factory snapping":
        "Insert yakalaması için dünya ızgarası aralığı",
    "Conform Asset": "Varlığı Yüzeye Sar",
    "Wrap placed parts onto the surface with a shrinkwrap (wrap / conform)":
        "Yerleştirilen parçaları shrinkwrap ile yüzeye sar",
    "Transfer Shading": "Gölgelemeyi Aktar",
    "Give placed parts the surface object's active material and smooth-shading state":
        "Yerleştirilen parçalar yüzey nesnesinin malzemesini ve yumuşak "
        "gölgelemesini alsın",
    "Non-Destructive": "Kalıcı Olmayan Kesim",
    "Leave a live modifier instead of applying the boolean; stash cutters in a "
    "separate 'Hardflow Cutters' collection (non-destructive)":
        "Boolean'ı uygulamak yerine canlı bir değiştirici bırak; kesiciler 'Hardflow "
        "Cutters' koleksiyonunda durur ve kesim sonradan düzenlenebilir",
    "Multi Object": "Çoklu Nesne",
    "Apply CUT/MAKE to all selected mesh objects (single cutter, multiple targets)":
        "Kes ve Birleştir seçili bütün meshlere uygulansın (tek kesici, çok hedef)",
    "Clean After Cut": "Kesimden Sonra Temizle",
    "Clean up the mesh after a destructive cut (remove doubles + merge coplanar faces)":
        "Kalıcı kesimden sonra meshi temizle (çakışan köşeler ve aynı düzlemdeki "
        "yüzler)",
    "Re-quad Cut N-gons": "Kesim Yüzlerini Dörtgenle",
    "After a destructive boolean cut, triangulate + rejoin the n-gons the cut left "
    "so the surface stays quad-friendly (core.geometry.dissolve_boolean_ngons)":
        "Kalıcı kesimden sonra kalan çok kenarlı yüzleri üçgenleyip yeniden "
        "birleştir, yüzey dörtgene yakın kalsın",
    "Cut-to-Trim": "Kesimden Şeride",
    "After a boolean CUT, auto-route a pipe/panel-line along the drawn cut boundary "
    "(draped onto the surface) so the cut is instantly detailed -- the Hard-Surface "
    "-> Decal bridge":
        "Kesimden sonra çizilen sınır boyunca yüzeye oturan bir boru ya da panel "
        "çizgisi yerleştir; kesim hemen ayrıntılanır",
    "Trim Radius (m)": "Şerit Yarıçapı (m)",
    "Cross-section radius of the auto-placed cut-boundary pipe / panel line":
        "Kesim sınırına yerleştirilen borunun ya da panel çizgisinin yarıçapı",
    "Trim Lift (m)": "Şerit Yüksekliği (m)",
    "Lift the auto trim above the surface (0 = rest on it; negative recesses it into "
    "a panel groove)":
        "Şeridi yüzeyin üstüne kaldır (0 = üstünde durur, eksi değer oluğa gömer)",
    "Fix Shading After Cut": "Kesimden Sonra Gölgelemeyi Düzelt",
    "Snapshot the target's clean normals before a destructive cut and bind a Data "
    "Transfer modifier afterwards, so the n-gon faces the boolean leaves shade flat "
    "instead of smearing (the boolean-shading fix)":
        "Kalıcı kesimden önce hedefin temiz normallerini sakla, sonra geri aktar; "
        "boolean'ın bıraktığı yüzler lekelenmeden düz gölgelenir",
    "Auto-Sort Modifier Stack": "Yığını Otomatik Sırala",
    "After a non-destructive cut, reorder the target's modifiers into hard-surface "
    "order (Booleans on top, Bevel below, Weighted Normal at the bottom)":
        "Canlı kesimden sonra değiştiricileri sıraya koy (Boolean üstte, Pah "
        "altında, Ağırlıklı Normal en altta)",
    "Set Depth With the Mouse": "Derinliği Fareyle Ayarla",
    "After drawing a shape, move the mouse to set how deep it goes and click; a "
    "click without moving cuts all the way through. Off: every shape cuts through "
    "right away":
        "Şekli çizdikten sonra derinlik için fareyi oynatıp tıklayın; oynatmadan "
        "tıklarsanız kesim boydan boya geçer. Kapalıyken her şekil hemen boydan boya "
        "keser",
    "Live Boolean Preview": "Canlı Boolean Önizlemesi",
    "While drawing a Cut/Make/Intersect, show the actual boolean RESULT live on the "
    "target (a temporary modifier, removed on commit/cancel) instead of only the "
    "wire cutter cage. Toggle with J while drawing; skipped on heavy targets for "
    "speed":
        "Kes, Birleştir ve Kesişim çizerken yalnız kesici kafesi yerine gerçek "
        "sonucu göster (geçici değiştirici). J ile açılır; ağır hedeflerde atlanır",
    "Remember Draw Settings": "Çizim Ayarlarını Hatırla",
    "Carry the in-draw settings (inset, array, mirror, bevel, depth, plane, grid) "
    "from one draw to the next for the rest of this Blender session, so repeated "
    "cuts with the toolbar tool don't reset what you just dialed in. Ctrl+S while "
    "drawing is still what makes a setting the saved default":
        "Çizim ayarlarını (iç ofset, dizi, ayna, pah, düzlem, ızgara) Blender "
        "kapanana kadar bir çizimden ötekine taşı. Kalıcı varsayılan yapmak için "
        "çizerken Ctrl+S",
    "Live Preview Vertex Cap": "Canlı Önizleme Köşe Sınırı",
    "Skip the live boolean RESULT (show only the wire cutter cage) on targets "
    "heavier than this vertex count, so a high-poly mesh stays responsive while "
    "drawing. Targets the cutter's bounding box doesn't even reach are skipped "
    "regardless":
        "Bundan ağır hedeflerde canlı sonuç gösterilmez, yalnız kesici kafesi "
        "çizilir; yoğun meshlerde çizim akıcı kalır",
    "Cutter Inset (m)": "Kesici İç Ofseti (m)",
    "Default amount the drawn loop is offset in (-) / out (+) before the cut; adjust "
    "live with - and = while drawing":
        "Çizilen şeklin kesimden önce içe (-) ya da dışa (+) kaydırılma miktarı; "
        "çizerken - ve = ile ayarlanır",
    "Bevel On Cut": "Kesim Kenarını Pahla",
    "Default: add a small angle-limited bevel to the target's cut edge so it reads "
    "chamfered; toggle live with B":
        "Varsayılan: kesim kenarına küçük bir pah ekle; B ile açılır",
    "Bevelled Cutter": "Pahlı Kesici",
    "Default: chamfer the cutter walls so the recess has bevelled sides; toggle live "
    "with C":
        "Varsayılan: kesicinin duvarlarını pahla, oyuğun kenarları eğimli olsun; C "
        "ile açılır",
    "Smart Edge Bevel": "Akıllı Kenar Pahı",
    "Object-Mode Edge Bevel starts in Smart mode: add support / holding loops and "
    "clean n-gons so the bevel survives Subdivision (toggle live with S). "
    "EXPERIMENTAL":
        "Kenar Pahı akıllı kipte başlasın: destek döngüleri ekler, çok kenarlı "
        "yüzleri temizler, pah Subdivision'da bozulmaz (S ile açılır). DENEYSEL",
    "Extrude Manifold": "Temiz Kesimle İt",
    "Push/Pull and the Offset recess start in Manifold mode: the orthogonal edges "
    "around the face are dissolved, so pushing INTO adjoining geometry cuts cleanly "
    "instead of leaving interior faces and stray edges (SketchUp-style push). Toggle "
    "live with D":
        "İt/Çek ve Ofset temiz kesim kipinde başlasın: içe itme komşu geometriyi "
        "gerçekten keser, içeride yüz ve kenar bırakmaz. D ile açılır",
    "Cutter Array": "Kesici Dizisi",
    "Default number of array copies stamped into one cutter; cycle live with A (axis "
    "with D)":
        "Tek kesiciye basılan varsayılan kopya sayısı; A ile değişir (eksen D)",
    "Array Axis": "Dizi Ekseni",
    "World axis the cutter array repeats along; Radial spins the copies about the "
    "construction-plane / grid origin (set it live with H) for bolt circles":
        "Kesici dizisinin ilerlediği dünya ekseni; Radyal kopyaları ızgara merkezi "
        "etrafında döndürür (merkezi H ile koyun), cıvata daireleri için",
    "Vent Slot Ratio": "Menfez Açıklık Oranı",
    "VENT shape: fraction of each pitch that is open slot (the rest stays solid rib; "
    "border ribs match)":
        "Menfez şeklinde her adımın açık kalan kısmı; gerisi kaburgadır",
    "Boolean Solver": "Boolean Çözücü",
    "Line Color": "Çizgi Rengi",
    "Fill Color": "Dolgu Rengi",
    "Grid Color": "Izgara Rengi",
    "Line Width (px)": "Çizgi Kalınlığı (px)",
    "Thickness of the drawn shape outline (scaled by the UI scale)":
        "Çizilen şeklin çizgi kalınlığı (arayüz ölçeğiyle büyür)",
    "Snapping & Grid": "Yakalama & Izgara",
    "Boolean & Cutters": "Boolean & Kesiciler",
    "Direct Modeling (Push/Pull, Offset)": "Doğrudan Modelleme (İt/Çek, Ofset)",
    "Curves (Pipe / Cable / Sweep)": "Eğriler (Boru / Kablo / Süpürme)",
    "Decals": "Decal'lar",
    "Assets / INSERTs": "Varlıklar / INSERT'ler",
    "Appearance": "Görünüm",
    "Shortcuts": "Kısayollar",
    "Live preview": "Canlı önizleme",
    "Cutter defaults (seed the next draw)": "Kesici varsayılanları (sonraki çizim)",
    "Topology & shading": "Topoloji & gölgeleme",
    "Cut-to-Trim (Decal bridge)": "Kesimden Şeride (Decal köprüsü)",
    "Depth (image decals)": "Derinlik (görsel decal'lar)",
    "Live-preview colors": "Önizleme renkleri",
    "View": "Bakış",
    "Perpendicular to the view (screen-aligned)": "Bakışa dik (ekrana paralel)",
    "Aligned to the face under the first click": "İlk tıklamanın altındaki yüze hizalı",
    "Edges": "Kenarlar",
    "Aligned to the selected edit-mesh edge(s)": "Seçili kenarlara hizalı",
    "World X-axis aligned grid": "Dünya X eksenine hizalı ızgara",
    "World Y-axis aligned grid": "Dünya Y eksenine hizalı ızgara",
    "World Z-axis aligned grid": "Dünya Z eksenine hizalı ızgara",
    "Active Object": "Aktif Nesne",
    "Snap to the active object's geometry only (faster, predictable)":
        "Yalnız aktif nesnenin geometrisine yakala (hızlı, öngörülebilir)",
    "Visible Meshes": "Görünen Meshler",
    "Snap to any visible mesh under the cursor (vertex count is capped for performance)":
        "İmlecin altındaki her görünen meshe yakala (köşe sayısı sınırlıdır)",
    "Round": "Yuvarlak",
    "Round curve bevel (classic pipe)": "Yuvarlak eğri pahı (klasik boru)",
    "Square": "Kare",
    "Square swept cross-section": "Kare kesitli boru",
    "Rectangular": "Dikdörtgen",
    "Wide rectangular swept cross-section": "Geniş dikdörtgen kesitli boru",
    "DIFFERENCE -- carve the part out of the surface": "Parçayı yüzeyden oy",
    "UNION -- merge the part into the surface": "Parçayı yüzeyle birleştir",
    "Off": "Kapalı",
    "No automatic trim after a cut": "Kesimden sonra şerit eklenmez",
    "Round pipe/cable along the cut boundary": "Kesim sınırı boyunca yuvarlak boru",
    "Thin recessed panel-line along the cut boundary (small round bead)":
        "Kesim sınırı boyunca ince, gömük panel çizgisi",
    "Spin the copies about the grid origin":
        "Kopyaları ızgara merkezi etrafında döndür",
    "Exact": "Hassas",
    "More accurate, slower": "Daha doğru, daha yavaş",
    "Fast": "Hızlı",
    "Faster, more fragile": "Daha hızlı, daha kırılgan",
    "Manifold": "Manifold",
    "Fastest; manifold meshes only (Blender 4.5+)":
        "En hızlısı; yalnız kapalı meshler (Blender 4.5+)",

    # --- operators/assets.py ---
    "Place Asset": "Varlık Yerleştir",
    "Place a kit part (INSERT) onto the surface under the cursor (wheel = scale, [ / "
    "] = roll, click = place)":
        "İmlecin altındaki yüzeye bir parça (INSERT) yerleştir (tekerlek = ölçek, [ "
        "/ ] = döndür, tık = yerleştir)",
    "Asset from .blend": ".blend Dosyasından Varlık",
    "Pick a .blend file and place its objects as an INSERT":
        "Bir .blend seç ve nesnelerini INSERT olarak yerleştir",
    "Place Library Asset": "Kitaplıktan Varlık Yerleştir",
    "Place this library .blend as an INSERT on the surface":
        "Bu kitaplık parçasını yüzeye INSERT olarak yerleştir",
    "Material INSERT": "Malzeme INSERT'i",
    "Append the first material from a .blend and apply it to the selected meshes "
    "(material insert)":
        "Bir .blend dosyasındaki ilk malzemeyi seçili meshlere uygula",
    "Export INSERT": "INSERT Dışa Aktar",
    "Write the selected objects to a .blend in the asset library and mark them as "
    "assets (asset-pack INSERT export)":
        "Seçili nesneleri varlık kitaplığına .blend olarak yaz ve varlık olarak "
        "işaretle",
    "Mark as Asset": "Varlık Olarak İşaretle",
    "Mark the selected objects as Blender assets (Asset Browser) and generate "
    "previews, so kit parts can be dragged in":
        "Seçili nesneleri Blender varlığı yap ve önizlemelerini üret",
    "Asset .blend": "Varlık .blend",
    "Library file whose objects are appended as the INSERT":
        "Nesneleri INSERT olarak eklenen kitaplık dosyası",
    "Object": "Nesne",
    "Append only this object from the library file, instead of everything in it -- "
    "the Asset Shelf passes the clicked asset's name, since one .blend can hold many "
    "assets":
        "Dosyadaki her şey yerine yalnız bu nesneyi ekle",
    "Scale": "Ölçek",
    "Roll (rad)": "Dönüş (rad)",
    "INSERT Name": "INSERT Adı",
    "Click place · Wheel size · [ ] roll · Esc cancel":
        "Tık yerleştir · Tekerlek boyut · [ ] döndür · Esc vazgeç",
    "Asset: %s": "Varlık: %s",
    "Scale: %.3f   Mode: %s": "Ölçek: %.3f   Kip: %s",
    "Target: %s": "Hedef: %s",
    "No surface under cursor": "İmlecin altında yüzey yok",

    # --- operators/bake.py ---
    "Build Bake Cage": "Bake Kafesi Kur",
    "Build a bake cage from the active low poly: a copy pushed out along its "
    "normals, so the bake's rays stay coherent across hard edges instead of fanning "
    "out":
        "Aktif düşük poligondan bir bake kafesi kur: normalleri boyunca dışa itilmiş "
        "bir kopya, ışınlar sert kenarlarda dağılmaz",
    "Bake High to Low": "Yüksekten Düşüğe Bake",
    "Bake the selected high poly onto the active low poly through a cage. Needs the "
    "low poly unwrapped -- the HF Output > Game-Ready panel's Unwrap does that)":
        "Seçili yüksek poligonu kafesle aktif düşük poligona bake et. Düşük "
        "poligonun UV'si açılmış olmalı (HF Output > Oyuna Hazır)",
    "Normal": "Normal",
    "Tangent-space normal map -- the reason to bake": "Teğet uzayında normal haritası",
    "Ambient Occlusion": "Ortam Örtülmesi (AO)",
    "Contact shadow from the high poly": "Yüksek poligondan temas gölgesi",
    "Roughness": "Pürüzlülük",
    "Roughness from the high poly's materials":
        "Yüksek poligonun malzemelerinden pürüzlülük",
    "Combined": "Birleşik",
    "Full shaded result": "Gölgelenmiş tam sonuç",
    "Standoff": "Kafes Mesafesi",
    "How far the cage stands off the low poly. 0 = work it out from how far the high "
    "poly sticks out":
        "Kafesin düşük poligondan uzaklığı. 0 = yüksek poligonun taşmasına göre hesapla",
    "Type": "Tür",
    "Resolution": "Çözünürlük",
    "Cage Standoff": "Kafes Mesafesi",
    "0 = work it out from how far the high poly sticks out":
        "0 = yüksek poligonun taşmasına göre hesapla",
    "Use Cage": "Kafes Kullan",
    "Bake through a cage. Turning this off falls back to a plain ray distance, which "
    "skews the rays at hard edges":
        "Kafesle bake et. Kapalıyken düz ışın mesafesi kullanılır, sert kenarlarda "
        "ışınlar eğilir",
    "Margin (px)": "Kenar Payı (px)",
    "Bleed the result this far past each island, so mip-maps do not pull the "
    "background in":
        "Sonucu her adanın bu kadar dışına taşır, mip-map arka planı içeri almasın",
    "Samples": "Örnek Sayısı",
    "Cycles samples. A normal bake needs very few; AO wants more":
        "Cycles örnekleri. Normal haritasına çok azı yeter, AO daha fazlasını ister",

    # --- operators/boolean_ops.py ---
    "Boolean the selected meshes using the active object as the cutter (Difference / "
    "Union / Intersect / Slice)":
        "Aktif nesneyi kesici yaparak seçili meshlere boolean uygula (Fark / "
        "Birleşim / Kesişim / Dilimle)",
    "Difference": "Fark",
    "Cut the cutter out of the targets (CUT)": "Kesiciyi hedeflerden oy",
    "Union": "Birleşim",
    "Merge the cutter into the targets (MAKE)": "Kesiciyi hedeflerle birleştir",
    "Keep only the overlap": "Yalnız örtüşen kısmı tut",
    "Split each target in two along the cutter": "Her hedefi kesici boyunca ikiye böl",
    "Operation": "İşlem",

    # --- operators/construction.py ---
    "Hardflow Loft": "Loft",
    "Bridge two selected profile objects into a solid (loft / bridge); the two loops "
    "need an equal vertex count":
        "İki seçili profili dolu bir gövdeyle bağla; iki halkanın köşe sayısı eşit "
        "olmalı",
    "Add Primitive": "Temel Şekil Ekle",
    "Create a starter primitive at the 3D cursor to model on with the "
    "direct-modeling tools (Push/Pull, Offset, draw)":
        "3B imlece modellemeye başlanacak bir temel şekil ekle",
    "Add Guide Line": "Kılavuz Çizgi Ekle",
    "Add a construction guide line at the 3D cursor to snap against (construction "
    "guides)":
        "3B imlece yakalama için bir kılavuz çizgi ekle",
    "Add Construction Grid": "Yapı Izgarası Ekle",
    "Add a wire reference grid at the 3D cursor to model against (a construction plane)":
        "3B imlece referans için tel bir ızgara ekle",
    "XY (Top)": "XY (Üst)",
    "Ground plane, normal +Z": "Zemin düzlemi, normali +Z",
    "XZ (Front)": "XZ (Ön)",
    "Front plane, normal -Y": "Ön düzlem, normali -Y",
    "YZ (Side)": "YZ (Yan)",
    "Side plane, normal +X": "Yan düzlem, normali +X",
    "Cap Ends": "Uçları Kapat",
    "Size (m)": "Boyut (m)",
    "Radius (m)": "Yarıçap (m)",
    "Inner Radius (m)": "İç Yarıçap (m)",
    "Height (m)": "Yükseklik (m)",
    "Segments": "Bölümler",
    "Axis": "Eksen",
    "Length (m)": "Uzunluk (m)",
    "Half Extent (m)": "Yarı Boy (m)",
    "The grid spans +/- this distance on both axes":
        "Izgara her iki eksende bu kadar uzanır",
    "Spacing (m)": "Aralık (m)",
    "Distance between grid lines": "Izgara çizgileri arasındaki mesafe",
    "A solid cube": "Dolu bir küp",
    "A flat square face": "Düz kare bir yüz",
    "A capped cylinder": "Kapalı bir silindir",
    "A cone": "Bir koni",
    "A UV sphere": "Bir UV küre",
    "A hollow tube (cylinder with a bore)": "İçi boş bir tüp",

    # --- operators/cut_params.py ---
    "Replace the cutter's mesh with the one its cut parameters describe, discarding "
    "edits made by hand":
        "Kesicinin meshini kesim değerlerinin tarif ettiğiyle değiştir; elle yapılan "
        "düzenlemeler gider",
    "Show Values": "Değerleri Göster",
    "Show this cut's values": "Bu kesimin değerlerini göster",
    "Width": "Genişlik",
    "Height": "Yükseklik",
    "Depth": "Derinlik",
    "Round the outline's corners (limited to half an edge)":
        "Dış çizginin köşelerini yuvarla (en çok kenarın yarısı)",
    "Corner Segments": "Köşe Bölümü",
    "Rotation": "Dönüş",
    "Inset": "İç Ofset",
    "Shrink (+) or grow (-) the outline": "Dış çizgiyi küçült (+) ya da büyüt (-)",
    "Sides": "Kenar Sayısı",
    "Copies": "Kopya",
    "Array": "Dizi",
    "Mirror": "Ayna",
    "Chamfer the walls the cut leaves": "Kesimin bıraktığı duvarları pahla",
    "Along world X": "Dünya X boyunca",
    "Along world Y": "Dünya Y boyunca",
    "Along world Z": "Dünya Z boyunca",
    "Around the drawing plane's origin": "Çizim düzleminin merkezi etrafında",
    "None": "Yok",
    "No mirrored copy": "Aynalı kopya yok",

    # --- operators/cutters.py ---
    "Apply all live Hardflow booleans on the active object (bake); delete cutters no "
    "longer used":
        "Aktif nesnedeki bütün canlı Hardflow kesimlerini kalıcı yap; artık "
        "kullanılmayan kesicileri sil",
    "Select Cutter": "Kesiciyi Seç",
    "Make the cutter visible, select and activate it (to edit)":
        "Kesiciyi görünür yap, seç ve aktif et (düzenlemek için)",
    "Delete Cutter": "Kesiciyi Sil",
    "Remove this cut: its cutter and the modifiers that use it":
        "Bu kesimi kaldır: kesicisi ve onu kullanan değiştiriciler",
    "Copy the selected faces into a new standalone cutter object (optionally "
    "solidified into a closed volume), at the same world transform -- reuse the "
    "exact form to cut somewhere else. Edit Mode, face selection":
        "Seçili yüzleri ayrı bir kesici nesneye kopyala (istenirse kapalı hacim "
        "olarak), aynı biçimi başka yerde kullan. Düzenleme Kipi, yüz seçimi",
    "Step through the cutters that carved the active object: reveal one cutter, "
    "select it (to move / edit / delete), and hide the rest. Wheel / arrows scroll, "
    "Enter keeps the shown cutter selected, Esc restores visibility":
        "Aktif nesneyi oyan kesiciler arasında gez: birini göster ve seç, ötekileri "
        "gizle. Tekerlek ya da oklar gezer, Enter gösterileni seçili bırakır, Esc "
        "geri alır",
    "Delete Cutters": "Kesicileri Sil",
    "After applying, delete cutters not used anywhere else":
        "Uyguladıktan sonra başka yerde kullanılmayan kesicileri sil",
    "Thickness": "Kalınlık",
    "Solidify the extracted patch into a closed volume by this much (0 = leave a "
    "flat face patch)":
        "Alınan yüzleri bu kadar kalınlaştırıp kapalı hacim yap (0 = düz bırak)",
    "Stash As Cutter": "Kesici Olarak Sakla",
    "Move the new object into the Hardflow Cutters collection and show it as wire":
        "Yeni nesneyi Hardflow Cutters koleksiyonuna taşı ve tel göster",

    # --- operators/decals.py ---
    "Place Decal": "Decal Yerleştir",
    "Stick a decal onto the surface under the cursor (wheel = scale, [ / ] = roll, "
    "click = place)":
        "İmlecin altındaki yüzeye decal yapıştır (tekerlek = ölçek, [ / ] = döndür, "
        "tık = yerleştir)",
    "Select Decal": "Decal'ı Seç",
    "Make the decal visible, select and activate it (to edit)":
        "Decal'ı görünür yap, seç ve aktif et (düzenlemek için)",
    "Delete Decal": "Decal'ı Sil",
    "Delete the decal from the scene (reversible with undo)":
        "Decal'ı sahneden sil (geri alınabilir)",
    "Bake Decal to Map": "Decal'ı Haritaya Bake Et",
    "Bake the decal's detail into an image on the target mesh (Cycles, "
    "selected-to-active). Target needs a UV map":
        "Decal ayrıntısını hedef meshin bir görseline bake et (Cycles). Hedefte UV "
        "haritası olmalı",
    "Decal from Image": "Görselden Decal",
    "Pick an image file and place it as a decal on the surface (color + alpha, sized "
    "to the image's aspect ratio)":
        "Bir görsel dosyası seç ve yüzeye decal olarak yerleştir (renk + saydamlık, "
        "görselin oranında)",
    "Load Height Map": "Yükseklik Haritası Yükle",
    "Load a grayscale image as the decal height map -- drives Parallax + Relief "
    "depth independently of the color image. Clears the field if the browser is "
    "cancelled elsewhere":
        "Decal derinliği için gri bir görsel yükle; derinlik renk görselinden "
        "bağımsız olur",
    "Place Library Decal": "Kitaplıktan Decal Yerleştir",
    "Load this library image and place it as a decal on the surface":
        "Bu kitaplık görselini yüzeye decal olarak yerleştir",
    "Trim Sheet from Image": "Görselden Trim Sheet",
    "Pick a trim-sheet image and place one of its grid cells as a decal (cycle cells "
    "with Up/Down while placing)":
        "Bir trim sheet görseli seç ve bir hücresini decal olarak yerleştir "
        "(hücreler Yukarı/Aşağı ile değişir)",
    "Match Decal to Surface": "Decal'ı Yüzeyle Eşleştir",
    "Match the decal's blend (metallic / roughness / tint) to its target's active "
    "material so it reads as the same surface (material match)":
        "Decal'ın metalik, pürüzlülük ve renk değerlerini hedefin malzemesine "
        "eşitle, aynı yüzey gibi görünsün",
    "Re-trim Decal": "Decal Hücresini Değiştir",
    "Change which trim-sheet cell a placed decal uses by rewriting its UVs "
    "(interactive trim-UV editor)":
        "Yerleştirilmiş decal'ın kullandığı trim sheet hücresini değiştir",
    "Auto-cut Decal to Surface": "Decal'ı Yüzeye Göre Kırp",
    "Subdivide the decal and trim faces that float over a boolean cut / edge so it "
    "follows the surface boundary":
        "Decal'ı böl ve bir kesimin ya da kenarın üstünde boşta kalan yüzleri at, "
        "yüzey sınırını izlesin",
    "Transfer Decal to Surface": "Decal'ı Yüzeye Taşı",
    "Move the selected decal(s) onto the active mesh: re-point their shrinkwrap and "
    "re-parent, keeping the world pose (decal transfer)":
        "Seçili decal'ları aktif meshe bağla, dünyadaki yerleri değişmez",
    "Create Decal (Bake)": "Decal Oluştur (Bake)",
    "Bake the selected high-poly source's normal onto the active plane and save it "
    "into the decal library (create decal). Active plane needs a UV map":
        "Seçili yüksek poligonun normalini aktif düzleme bake et ve decal "
        "kitaplığına kaydet. Düzlemde UV haritası olmalı",
    "Rename Library Decal": "Kitaplık Decal'ını Adlandır",
    "Rename a decal image file in the library folder":
        "Kitaplık klasöründeki bir decal görselinin adını değiştir",
    "Delete Library Decal": "Kitaplık Decal'ını Sil",
    "Delete a decal image file from the library folder":
        "Kitaplık klasöründen bir decal görselini sil",
    "Atlas Image Decals": "Decal'ları Atlasla",
    "Pack all image decals' textures into one atlas image and retarget their UVs + "
    "material to it (fewer materials)":
        "Bütün görsel decal'ların dokularını tek görselde topla, UV ve malzemelerini "
        "ona bağla (daha az malzeme)",
    "Image": "Görsel",
    "Name of an already-loaded image; when set, the decal carries this image "
    "(color+alpha) sized to its aspect ratio":
        "Yüklü bir görselin adı; verilirse decal bu görseli kendi oranında taşır",
    "Trim Columns": "Trim Sütunu",
    "Trim-sheet column count; 0 = use the whole image":
        "Trim sheet sütun sayısı; 0 = görselin tamamı",
    "Trim Rows": "Trim Satırı",
    "Trim-sheet row count; 0 = use the whole image":
        "Trim sheet satır sayısı; 0 = görselin tamamı",
    "Trim Cell": "Trim Hücresi",
    "Which grid cell of the trim sheet to place (cycle with Up/Down arrows)":
        "Trim sheet'in hangi hücresi yerleştirilecek (Yukarı/Aşağı ile değişir)",
    "Trim Region": "Trim Bölgesi",
    "Index into the image's custom trim regions (hardflow_trim); -1 = not using a "
    "stored region":
        "Görselin kayıtlı trim bölgelerindeki sırası; -1 = bölge kullanma",
    "Bake": "Bake",
    "Columns": "Sütun",
    "Rows": "Satır",
    "Cell": "Hücre",
    "Subdivisions": "Alt Bölüm",
    "Max Gap (m)": "En Fazla Boşluk (m)",
    "Decal Name": "Decal Adı",
    "New Name": "Yeni Ad",
    "Decal: %s": "Decal: %s",
    "Size: %s": "Boyut: %s",
    "Bake the decal's surface normal detail":
        "Decal'ın yüzey normali ayrıntısını bake et",
    "Bake the decal's full shaded color": "Decal'ın gölgelenmiş rengini bake et",
    "Trim region: %s %d/%d (Up/Down)": "Trim bölgesi: %s %d/%d (Yukarı/Aşağı)",
    "Trim cell %d/%d (Up/Down), %dx%d sheet":
        "Trim hücresi %d/%d (Yukarı/Aşağı), %dx%d sayfa",

    # --- operators/draw_cut.py ---
    "Hardflow Draw": "Hardflow Çiz",
    "Freeform polygon": "Serbest çokgen",
    "Regular polygon (side count from preferences / [ ])":
        "Düzgün çokgen (kenar sayısı tercihlerden ya da [ ] ile)",
    "Rounded-rectangle / stadium (cap segments from [ ])":
        "Yuvarlak uçlu yuva (uç bölümü [ ] ile)",
    "N-pointed star (point count from [ ])": "Çok köşeli yıldız (köşe sayısı [ ] ile)",
    "Filled circular sector / pie wedge (sweep from [ ])":
        "Dolu daire dilimi (açı [ ] ile)",
    "Vent / grill: parallel louvre slots filling the drawn rectangle (slat count "
    "from [ ], slot ratio from preferences)":
        "Menfez: çizilen dikdörtgeni dolduran paralel yarıklar (sayı [ ] ile, "
        "açıklık tercihlerden)",
    "Boolean DIFFERENCE": "Şekli yüzeyden oy",
    "Slice the object in two": "Nesneyi ikiye böl",
    "Add geometry (UNION)": "Şekli yüzeye ekle",
    "Add the drawn shape as a separate solid (no boolean)":
        "Çizilen şekli ayrı bir katı olarak ekle (boolean yok)",
    "Boolean INTERSECT (keep only what's inside the drawn volume)":
        "Yalnız çizilen hacmin içini tut",
    "Face": "Yüz",
    "Create a new face (create face, not boolean)":
        "Yeni bir yüz oluştur (boolean değil)",
    "Score the surface only (zero-depth cut, no boolean)":
        "Yalnız yüzeyi çiz (derinliksiz, boolean yok)",
    "Default": "Varsayılan",
    "Use the Boolean Solver set in the preferences":
        "Tercihlerdeki Boolean çözücüyü kullan",
    "Accurate, handles overlaps, slower": "Doğru, örtüşmeleri çözer, daha yavaş",
    "Fast, no overlap support": "Hızlı, örtüşme desteği yok",
    "Fixed": "Düz",
    "Straight extrude along the drawing plane normal":
        "Çizim düzleminin normali boyunca düz uzat",
    "Project": "Perspektif",
    "Taper the cut along the camera rays (perspective)":
        "Kesimi kamera ışınları boyunca daralt (perspektif)",
    "Use Panel Mode": "Panel İşlemini Kullan",
    "Take the operation from the N-panel's Mode dropdown (Scene.hardflow_draw_mode) "
    "instead of this property -- the toolbar tool sets this so one dropdown drives "
    "both":
        "İşlemi panelden al; araç çubuğundaki Çiz aracı bunu kullanır",
    "Solver": "Çözücü",
    "Orientation": "Yön",
    "Preset": "Ön Ayar",
    "Cut preset to place instead of drawing":
        "Çizmek yerine yerleştirilecek kesim ön ayarı",
    "Depth: %s": "Derinlik: %s",
    "Plane: %s": "Düzlem: %s",
    "All Keys": "Tüm Tuşlar",
    "Cancel": "Vazgeç",
    "Size: %s x %s": "Boyut: %s x %s",
    "Radius: %s": "Yarıçap: %s",
    "Points: %d": "Nokta: %d",
    "No active mesh: drawing a new solid": "Aktif mesh yok: yeni bir katı çiziliyor",
    "Draw    LMB place    Tab operation    Q-I shape    0-9 exact size    F1 all "
    "keys    Esc cancel":
        "Çiz    Sol tık nokta    Tab işlem    Q-I şekil    0-9 kesin ölçü    F1 tüm "
        "tuşlar    Esc vazgeç",
    "Vertex snap: mesh too dense, disabled": "Köşe yakalama kapalı: mesh çok yoğun",
    "Depth: automatic": "Derinlik: otomatik",
    "Depth: all the way through": "Derinlik: boydan boya",
    "(no face here: using the view)": "(burada yüz yok: bakış kullanılıyor)",
    "Close": "Kapat",
    "Cut preset not found": "Kesim ön ayarı bulunamadı",
    "Presets are placed in Object Mode": "Ön ayarlar Nesne Kipinde yerleştirilir",
    "(Ctrl+Click an edge to align to it)": "(hizalamak için kenara Ctrl+Tık)",
    "Live": "Canlı",
    "Permanent": "Kalıcı",
    "Inset %s": "İç ofset %s",
    "Rotated %.0f°": "Döndü %.0f°",
    "Array x%d %s": "Dizi x%d %s",
    "Mirror %s": "Ayna %s",
    "Grid rotated %.0f°": "Izgara döndü %.0f°",
    "Grid %s": "Izgara %s",
    "Click": "Tık",
    "Place": "Yerleştir",
    "Ctrl+Wheel": "Ctrl+Tekerlek",
    "Size": "Boyut",
    "Apply": "Uygula",
    "Through": "Boydan Boya",
    "Last Depth": "Son Derinlik",
    "Slats: %d": "Yarık: %d",
    "Diameter: %s": "Çap: %s",
    "Segment: %s": "Parça: %s",
    "Sides: %d": "Kenar: %d",
    "Sweep: %.0f°": "Açı: %.0f°",

    # --- operators/drop.py ---
    "Hardflow Decal": "Hardflow Decal",
    "Hardflow INSERT": "Hardflow INSERT",

    # --- operators/edge_tool.py ---
    "Hardflow Edge Bevel": "Hardflow Kenar Pahı",
    "Bevel an edge by dragging, without entering Edit Mode":
        "Düzenleme Kipine girmeden, sürükleyerek bir kenarı pahla",
    "Hardflow Loop Cut": "Hardflow Döngü Kesme",
    "Insert an edge loop by picking an edge, without Edit Mode":
        "Düzenleme Kipine girmeden, kenar seçerek döngü ekle",
    "Loop": "Döngü",
    "Smart": "Akıllı",
    "Repeat": "Tekrarla",
    "Snap": "Yakala",
    "Drag": "Sürükle",
    "Slide": "Kaydır",
    "Segments: %d": "Bölüm: %d",
    "Loops: %d": "Döngü: %d",
    "Click an edge to bevel it": "Pahlamak için bir kenara tıklayın",
    "Width: %s": "Genişlik: %s",
    "Loop of %d edges": "%d kenarlık döngü",
    "Smart: tightness %.1f": "Akıllı: sıkılık %.1f",
    "Click an edge to add a loop across it": "Döngü eklemek için bir kenara tıklayın",
    "Slide %+.0f%%": "Kaydırma %+.0f%%",
    "%d support loops": "%d destek döngüsü",
    "%d sides too small": "%d kenar çok küçük",

    # --- operators/gameready.py ---
    "Game-Ready Audit": "Oyuna Hazır Denetimi",
    "Check the selected mesh(es) for what an engine will object to: unapplied scale, "
    "inverted normals, non-manifold geometry, n-gons, loose geometry, missing UVs "
    "and texel density":
        "Seçili meshlerde oyun motorunun itiraz edeceği şeylere bak: uygulanmamış "
        "ölçek, ters normal, açık geometri, çok kenarlı yüz, boşta köşe, eksik UV ve "
        "doku yoğunluğu",
    "Fix": "Düzelt",
    "Apply the fix for this audit finding": "Bu bulgunun düzeltmesini uygula",

    # --- operators/hardops.py ---
    "Hardflow Edge Weight": "Hardflow Kenar Ağırlığı",
    "Set bevel weight / crease on the selected edges so a weight-limited Bevel or "
    "creased Subdivision can act on them (Edit Mode)":
        "Seçili kenarlara pah ağırlığı ya da crease ver (Düzenleme Kipi)",
    "Hardflow Display Toggle": "Hardflow Görünüm",
    "Quick viewport toggles: wireframe / sharp edges / cutters":
        "Hızlı görünüm düğmeleri: tel / keskin kenarlar / kesiciler",
    "Hardflow Random Colors": "Hardflow Rastgele Renkler",
    "Assign a random viewport color to each selected object for fast block-out "
    "readability (sets shading to Object color)":
        "Seçili nesnelere rastgele görünüm rengi ver, blokları ayırt etmek kolaylaşır",
    "Hardflow Copy Material": "Hardflow Malzeme Kopyala",
    "Copy the active object's active material to all selected meshes":
        "Aktif nesnenin malzemesini seçili bütün meshlere kopyala",
    "Smart Sharpen / Init HardSurface": "Akıllı Keskinleştir / Sert Yüzey Hazırla",
    "One-shot hard-surface init on the selected mesh(es): mark the hard edges sharp "
    "+ weighted by dihedral angle, add an angle-driven non-destructive Bevel, and "
    "cap the stack with a Weighted Normal so the shading reads clean. Re-runs / F9 "
    "update the same modifiers in place (never stacks copies)":
        "Seçili meshleri tek adımda hazırla: sert kenarları açıya göre işaretle, "
        "canlı bir Pah ekle, en alta Ağırlıklı Normal koy. Yeniden çalıştırınca aynı "
        "değiştiriciler güncellenir",
    "Sort Modifier Stack": "Değiştirici Yığınını Sırala",
    "Reorder the active object's modifiers into hard-surface order: Booleans on top, "
    "Bevel below them, Weighted Normal / Triangulate at the bottom. Mirror sits "
    "below the booleans (or above, with 'Mirror First')":
        "Aktif nesnenin değiştiricilerini sıraya koy: Boolean üstte, Pah altında, "
        "Ağırlıklı Normal ve Triangulate en altta. Ayna boolean'ların altındadır (ya "
        "da istenirse üstünde)",
    "Fix Boolean Shading": "Boolean Gölgelemesini Düzelt",
    "Kill the smeared shading a boolean leaves on n-gon faces: angle-based smooth "
    "shading + a face-area Weighted Normal so flat faces around the cut read crisp. "
    "Re-runs update in place; the stack is left in hard-surface order":
        "Boolean'ın yüzlerde bıraktığı lekeli gölgelemeyi gider: açıya göre yumuşak "
        "gölgeleme ve Ağırlıklı Normal. Yeniden çalıştırınca yerinde güncellenir",
    "Make the active mesh's normals point consistently outward (the common fix for "
    "booleans that won't cut)":
        "Aktif meshin normallerini dışa çevir (kesmeyen boolean'ların sık çözümü)",
    "Route a recessed groove or a raised weld bead along the selected edges -- the "
    "mesh's own edge flow becomes real panel-line geometry (closed loops sweep as "
    "one solid ring; T / X junctions split into clean strips)":
        "Seçili kenarlar boyunca gömük bir oluk ya da kabarık bir kaynak dikişi "
        "geçir; kapalı döngüler tek halka olur, T ve X birleşimleri ayrı şeritlere "
        "bölünür",
    "Bevel Weight": "Pah Ağırlığı",
    "Crease": "Crease",
    "Set Bevel Weight": "Pah Ağırlığı Ver",
    "Set Crease": "Crease Ver",
    "Toggle": "Aç/Kapa",
    "Saturation": "Doygunluk",
    "Value": "Parlaklık",
    "Sharp Angle": "Keskinlik Açısı",
    "Edges whose dihedral face angle reaches this become hard (marked sharp + "
    "bevel-weighted)":
        "Yüz açısı buna ulaşan kenarlar sert sayılır (keskin işaretlenir ve pah "
        "ağırlığı alır)",
    "Auto Width": "Otomatik Genişlik",
    "Scale the bevel width to the object's smallest dimension instead of using a "
    "fixed width":
        "Sabit genişlik yerine pahı nesnenin en kısa ölçüsüne göre ayarla",
    "Bevel Width": "Pah Genişliği",
    "Bevel width at full edge weight (used when Auto Width is off)":
        "Tam ağırlıkta pah genişliği (Otomatik Genişlik kapalıyken)",
    "Profile": "Profil",
    "Micro Bevel (2-tier)": "Mikro Pah (iki kademe)",
    "Add a second, smaller angle-limited bevel below the main one so boolean-cut "
    "corners get a tight chamfer while the form edges keep the big weighted round -- "
    "a bevel hierarchy":
        "Ana pahın altına daha küçük, açıya bağlı ikinci bir pah ekle: kesim "
        "köşeleri ince, biçim kenarları büyük pah alır",
    "Micro Width": "Mikro Genişlik",
    "Width of the micro bevel; use 'Auto Width' to scale it to the object, else this "
    "fixed value":
        "Mikro pahın genişliği; Otomatik Genişlik açıksa nesneye göre ayarlanır",
    "Micro Segments": "Mikro Bölüm",
    "Micro Angle": "Mikro Açı",
    "Edges sharper than this get the micro bevel (boolean cuts are ~90 deg, so a "
    "40-60 deg threshold catches them)":
        "Bundan keskin kenarlar mikro pah alır (kesimler yaklaşık 90 derecedir, "
        "40-60 derece onları yakalar)",
    "Weighted Normal": "Ağırlıklı Normal",
    "Add a Weighted Normal modifier at the bottom of the stack so the beveled "
    "shading stays crisp":
        "Pahlı gölgeleme net kalsın diye yığının altına Ağırlıklı Normal ekle",
    "Also Crease": "Crease de Ver",
    "Also crease the hard edges (for a creased Subdivision)":
        "Sert kenarlara crease de ver (crease'li Subdivision için)",
    "Booleans First": "Önce Boolean'lar",
    "Keep booleans at the very top and place a Mirror just below them; turn off to "
    "mirror the raw form first (Mirror above the booleans)":
        "Boolean'ları en üstte tut, Ayna hemen altında olsun; kapalıyken önce ham "
        "biçim aynalanır",
    "All Selected": "Bütün Seçililer",
    "Sort every selected mesh, not just the active one":
        "Yalnız aktif nesneyi değil, seçili bütün meshleri sırala",
    "Smooth Angle": "Yumuşatma Açısı",
    "Add a face-area Weighted Normal modifier (the workhorse boolean-shading fix)":
        "Yüz alanına göre Ağırlıklı Normal ekle (boolean gölgelemesinin asıl çözümü)",
    "Style": "Biçim",
    "Radius": "Yarıçap",
    "Sweep radius: the groove's bite depth / the bead's height":
        "Süpürme yarıçapı: oluğun derinliği ya da dikişin yüksekliği",
    "Profile Segments": "Profil Bölümü",
    "Points around the swept cross-section":
        "Süpürülen kesitin çevresindeki nokta sayısı",
    "Keep the swept line as a live boolean modifier (the cutter is stashed like any "
    "other Hardflow cutter)":
        "Süpürülen çizgiyi canlı boolean olarak tut (kesici öteki Hardflow "
        "kesicileri gibi saklanır)",
    "Wireframe": "Tel Görünüm",
    "Show the active object as wireframe overlay": "Aktif nesneyi tel örtüyle göster",
    "Sharp Edges": "Keskin Kenarlar",
    "Show sharp edges in the viewport overlay": "Keskin kenarları görünümde göster",
    "Show/hide the Hardflow Cutters collection":
        "Hardflow Cutters koleksiyonunu göster/gizle",
    "Cut a recessed seam into the surface (DIFFERENCE)": "Yüzeye gömük bir dikiş aç",
    "Raise a weld bead proud of the surface (UNION)":
        "Yüzeyde kabarık bir kaynak dikişi oluştur",

    # --- operators/mirror.py ---
    "Hardflow Mirror": "Hardflow Ayna",
    "Mirror the selected mesh(es) in one press: the axis comes from the way you are "
    "looking, the half you can see is the one that is kept, and a live Mirror "
    "modifier lands in the right stack position. Re-runs / F9 update in place":
        "Seçili meshleri tek basışta aynala: eksen baktığınız yönden gelir, "
        "gördüğünüz yarı kalır, canlı Ayna değiştiricisi yığında doğru yere girer. "
        "Yeniden çalıştırınca yerinde güncellenir",
    "Modifier (live)": "Değiştirici (canlı)",
    "Add a live Mirror modifier and sort it into the hard-surface stack position -- "
    "keep modeling one half and watch both sides update":
        "Canlı bir Ayna değiştiricisi ekle ve yığında yerine koy; bir yarıyı "
        "modelleyin, iki taraf birden değişsin",
    "Bisect + Mirror": "Böl + Aynala",
    "Make it symmetric as real geometry now: cut on the mirror plane, discard the "
    "far half and mirror the near one, welded on the seam":
        "Şimdi gerçek geometri olarak simetrik yap: ayna düzleminden kes, uzak "
        "yarıyı at, yakını aynala, dikişte kaynat",
    "Take the axis from the viewport: the left-right axis of the way you are looking "
    "(never the depth axis)":
        "Ekseni bakıştan al: baktığınız yönün sağ-sol ekseni",
    "Mirror across the YZ plane": "YZ düzlemine göre aynala",
    "Mirror across the XZ plane": "XZ düzlemine göre aynala",
    "Mirror across the XY plane": "XY düzlemine göre aynala",
    "Object Origin": "Nesne Merkezi",
    "Mirror about the object's own origin": "Nesnenin kendi merkezine göre aynala",
    "3D Cursor": "3B İmleç",
    "Mirror about the 3D cursor (a hidden helper empty carries the plane for the "
    "modifier path)":
        "3B imlece göre aynala (düzlemi gizli bir yardımcı nesne taşır)",
    "Mirror the selected objects about the ACTIVE object's origin -- for mirroring a "
    "part across the hull it belongs to":
        "Seçili nesneleri aktif nesnenin merkezine göre aynala; bir parçayı ait "
        "olduğu gövdenin öbür yanına geçirmek için",
    "Pivot": "Merkez",
    "Flip Side": "Tarafı Çevir",
    "Keep the far half instead of the one facing you":
        "Size bakan yarı yerine uzak yarıyı tut",
    "Bisect": "Böl",
    "Trim geometry that crosses the mirror plane instead of letting the two halves "
    "overlap (modifier mode)":
        "Ayna düzlemini geçen geometriyi kırp, iki yarı üst üste binmesin "
        "(değiştirici kipi)",
    "Clip": "Sınırla",
    "Stop vertices from being dragged through the mirror plane (modifier mode)":
        "Köşelerin ayna düzleminden geçmesini engelle (değiştirici kipi)",
    "Merge Distance": "Kaynatma Mesafesi",
    "Weld vertices this close to the mirror plane; 0 leaves the seam open":
        "Ayna düzlemine bu kadar yakın köşeleri kaynat; 0 dikişi açık bırakır",
    "Where the new Mirror lands in the stack: just below the booleans (default), or "
    "above them to mirror the raw form. Same choice as Sort Modifier Stack":
        "Yeni Ayna'nın yığındaki yeri: boolean'ların hemen altı (varsayılan) ya da "
        "ham biçimi aynalamak için üstü",

    # --- operators/offset.py ---
    "Hardflow Offset": "Hardflow Ofset",
    "Inset a face's border inward by a measured distance (Offset)":
        "Bir yüzün kenarını ölçülü biçimde içe kaydır",
    "Inset distance of the face border": "Yüz kenarının iç ofset mesafesi",
    "Recess (-) / raise (+) depth of the inner face when Extrude is on":
        "Uzat açıkken iç yüzün derinliği: gömük (-) / kabarık (+)",
    "Extrude Inner": "İç Yüzü Uzat",
    "Also push/pull the inset face (recess / raised panel)":
        "İçe alınan yüzü de it/çek (gömük ya da kabarık panel)",
    "Face Index": "Yüz Sırası",
    "Extrude": "Uzat",
    "on geometry": "geometriye oturdu",
    "Click a face to offset its border": "Kenarını ofsetlemek için bir yüze tıklayın",
    "Thickness: %s": "Kalınlık: %s",

    # --- operators/pipe.py ---
    "Hardflow Pipe": "Hardflow Boru",
    "Draw a line on the surface, convert it to a round pipe":
        "Yüzeye bir çizgi çiz, yuvarlak boruya dönüşsün",
    "Hardflow Cable": "Hardflow Kablo",
    "Draw anchor points on the surface, connect them with a sagging cable / rope":
        "Yüzeyde noktalar koy, aralarına sarkan bir kablo ya da halat as",
    "Hardflow Sweep": "Hardflow Süpürme",
    "Draw a path and sweep a structural profile along it (Follow-Me / sweep): L / U "
    "/ T / I / box cross-sections, P cycles":
        "Bir yol çiz ve boyunca profil süpür: L / U / T / I / kutu kesitler, P ile "
        "değişir",
    "Hardflow Detail Along Path": "Hardflow Yol Boyunca Ayrıntı",
    "Repeat a detail mesh along the active curve (chain links, cable clips, "
    "corrugated hose...): an instanced copy with Array (Fit Curve) + Curve deform "
    "modifiers, fully non-destructive. Pick the mesh as Detail in the Curves panel, "
    "select a path curve, run":
        "Bir ayrıntı meshini aktif eğri boyunca tekrarla (zincir, kelepçe, "
        "hortum...). Kalıcı değildir. Eğriler panelinde Ayrıntı olarak meshi seçin, "
        "bir eğri seçip çalıştırın",
    "Along Axis": "Eksen",
    "Detail-object local axis laid along the curve (the array repeats and the curve "
    "deforms along it)":
        "Ayrıntı nesnesinin eğri boyunca dizilen yerel ekseni",
    "Merge Segments": "Parçaları Kaynat",
    "Weld coincident vertices between repeats (one continuous hose instead of "
    "separate links)":
        "Tekrarlar arasında çakışan köşeleri kaynat (ayrı halkalar yerine tek hortum)",
    "Wheel": "Tekerlek",
    "Clearance: %s": "Boşluk: %s",
    "Click points or drag to draw freehand":
        "Nokta için tıklayın ya da serbest çizmek için sürükleyin",
    "Follow": "İzle",
    "Smooth": "Yumuşat",
    "Gravity": "Yerçekimi",
    "Create": "Oluştur",
    "Repeat/deform along local +X (the usual)": "Yerel +X boyunca tekrarla (alışılmış)",
    "Repeat/deform along local +Y": "Yerel +Y boyunca tekrarla",
    "Repeat/deform along local +Z": "Yerel +Z boyunca tekrarla",
    "Slack: %.2fx": "Bolluk: %.2fx",
    "Sag: %s": "Sarkma: %s",

    # --- operators/presets.py ---
    "Save Cut as Preset": "Kesimi Ön Ayar Yap",
    "Keep this cut's shape and values to place it again anywhere":
        "Bu kesimin şeklini ve değerlerini sakla, istediğiniz yere yeniden yerleştirin",
    "Remove Cut Preset": "Kesim Ön Ayarını Sil",
    "Delete this preset of yours from the list": "Kendi ön ayarınızı listeden sil",
    "Name": "Ad",
    "Cut preset saved: %s": "Kesim ön ayarı kaydedildi: %s",

    # --- operators/push_pull.py ---
    "Hardflow Push/Pull": "Hardflow İt/Çek",
    "Extrude a face along its normal by dragging (Push/Pull)":
        "Bir yüzü sürükleyerek normali boyunca uzat",
    "Push / Pull": "İt / Çek",
    "Distance": "Mesafe",
    "Extrude distance along the face normal": "Yüz normali boyunca uzatma mesafesi",
    "Copy": "Kopya",
    "Keep the starting face and stack a new volume":
        "Başlangıç yüzünü bırak, üstüne yeni bir hacim ekle",
    "Manifold push: an INWARD push cuts the volume the face sweeps out of the mesh "
    "(boolean) instead of extruding into it, so it leaves a clean pocket -- or a "
    "hole when it goes all the way through -- with no buried side walls. Outward "
    "pulls stay a plain extrude":
        "Temiz kesim: içe itme, yüzün taradığı hacmi meshten keser; içeride duvar "
        "kalmaz, boydan boya geçerse delik olur. Dışa çekme düz uzatmadır",
    "Clean Cut": "Temiz Kesim",
    "Click a face to push or pull it": "İtip çekmek için bir yüze tıklayın",
    "Distance: %s": "Mesafe: %s",

    # --- operators/surface.py ---
    "Build a smooth quad surface from the selected curves: loft through sections, "
    "fill a four-sided boundary, or sweep the active curve along two rails":
        "Seçili eğrilerden yumuşak dörtgen yüzey kur: kesitlerden geçir, dört "
        "kenarlı sınırı doldur ya da aktif eğriyi iki ray boyunca süpür",
    "Auto": "Otomatik",
    "Patch when four curves close a loop, otherwise Loft":
        "Dört eğri kapalı bir halka yapıyorsa Yama, yoksa Loft",
    "Skin through all the selected curves, in spatial order":
        "Seçili bütün eğrilerden sırayla geçir",
    "Patch": "Yama",
    "Fill four curves that meet at their ends":
        "Uçları birleşen dört eğrinin içini doldur",
    "Sweep the ACTIVE curve along the other two":
        "Aktif eğriyi öteki ikisi boyunca süpür",
    "Method": "Yöntem",
    "Along Curves": "Eğri Boyunca",
    "Faces along each curve": "Her eğri boyunca yüz sayısı",
    "Between Curves": "Eğriler Arası",
    "Faces between two sections (Loft), or along the other direction (Patch, Two Rails)":
        "İki kesit arasındaki yüz sayısı (Loft) ya da öteki yöndeki (Yama, İki Ray)",
    "Smooth Loft": "Yumuşak Loft",
    "Curve the surface through the sections instead of running straight between them":
        "Kesitler arasında düz gitmek yerine yüzeyi eğ",
    "Flip": "Ters Çevir",
    "Turn the surface over": "Yüzeyi ters çevir",
    "Solidify the sheet (live modifier) so it can be cut; 0 leaves it open":
        "Yüzeyi kalınlaştır (canlı değiştirici), böylece kesilebilir; 0 açık bırakır",
    "spans": "aralık",
    "steps": "adım",

    # --- operators/trim_editor.py ---
    "Trim Sheet Editor": "Trim Sheet Düzenleyici",
    "Carve a trim sheet into custom UV rectangles: LMB drag = new region, drag "
    "handles = resize, C = split, X = delete":
        "Bir trim sheet'i serbest UV dikdörtgenlerine böl: sürükle = yeni bölge, "
        "tutamaç = boyutlandır, C = böl, X = sil",
    "Load Trim Sheet": "Trim Sheet Yükle",
    "Load an image and make it the active trim sheet to edit into custom UV regions":
        "Bir görsel yükle ve düzenlenecek trim sheet yap",
    "Remove Background (Chroma Key)": "Arka Planı Kaldır (Renk Anahtarı)",
    "Make a chosen colour transparent on the trim sheet -- knock out a green-screen "
    "/ flat background so the graphics on it separate cleanly. Sample the colour "
    "with the picker's eyedropper, or auto-sample the sheet corner":
        "Seçilen rengi trim sheet'te saydam yap, düz arka planı at. Rengi damlalıkla "
        "ya da köşeden örnekleyin",
    "Add Region": "Bölge Ekle",
    "Add a new UV region to the active trim sheet":
        "Trim sheet'e yeni bir UV bölgesi ekle",
    "Remove Region": "Bölgeyi Kaldır",
    "Remove this UV region from the active trim sheet":
        "Bu UV bölgesini trim sheet'ten kaldır",
    "Regions from Grid": "Izgaradan Bölgeler",
    "Fill the active trim sheet with an equal cols × rows grid of regions (a "
    "starting point to then tweak by hand)":
        "Trim sheet'i eşit sütun × satır bölgeyle doldur (elle düzenlemek için "
        "başlangıç)",
    "Place Region": "Bölgeyi Yerleştir",
    "Place this trim-sheet region as a decal on the surface under the cursor (cycle "
    "regions with Up/Down)":
        "Bu bölgeyi imlecin altındaki yüzeye decal olarak yerleştir (bölgeler "
        "Yukarı/Aşağı ile değişir)",
    "Apply Region to Decal": "Bölgeyi Decal'a Uygula",
    "Rewrite the selected decal's UVs to this trim-sheet region (re-trim without "
    "re-placing)":
        "Seçili decal'ın UV'sini bu bölgeye çevir (yeniden yerleştirmeden)",
    "Key Colour": "Anahtar Renk",
    "Background colour to remove (click the swatch, then use the eyedropper to "
    "sample it off the image)":
        "Kaldırılacak arka plan rengi (kutuya tıklayıp damlalıkla görselden alın)",
    "Tolerance": "Tolerans",
    "How close a pixel's colour must be to the key colour to be fully cut out (RGB "
    "distance)":
        "Bir pikselin silinmesi için anahtar renge ne kadar yakın olması gerektiği",
    "Edge Softness": "Kenar Yumuşaklığı",
    "Width of the feather band just past the tolerance where alpha fades out, for a "
    "soft anti-aliased edge":
        "Toleransın hemen ötesinde saydamlığın azaldığı bandın genişliği",
    "Sample From Corner": "Köşeden Örnekle",
    "Ignore the key colour above and take it from the average of the sheet's four "
    "corners (a flat background)":
        "Yukarıdaki rengi yok say, görselin dört köşesinin ortalamasını al",
    "Work on a Copy": "Kopyada Çalış",
    "Key a '<name>_cutout' copy and make it the active sheet, leaving the original "
    "untouched (safe / redo-clean). Off = edit the sheet in place":
        "'<ad>_cutout' adlı bir kopyada çalış ve onu aktif yap, özgün görsele "
        "dokunulmaz. Kapalı = yerinde düzenle",
    "Replace Existing": "Var Olanları Değiştir",
    "Drag: new region · Click: select · Handles: resize":
        "Sürükle: yeni bölge · Tık: seç · Tutamaç: boyutlandır",
    "Snap 1/%d · [ ] or Wheel: density": "Yakalama 1/%d · [ ] ya da Tekerlek: sıklık",
    "Split │": "Böl │",
    "Split ─": "Böl ─",
    "Delete": "Sil",
    "Add": "Ekle",
    "Next": "Sonraki",
    "Region %s: %d × %d px": "Bölge %s: %d × %d px",

    # --- operators/unwrap.py ---
    "Mark Cut Seams": "Kesim Dikişlerini İşaretle",
    "Mark UV seams along the hard edges -- on a Hardflow model that means along the "
    "boolean cuts, because Smart Sharpen marked them while cutting. Unmarked edges "
    "fall back to the dihedral angle":
        "Sert kenarlara UV dikişi koy; Hardflow modelinde bunlar kesimlerdir, çünkü "
        "Akıllı Keskinleştir onları işaretler. İşaretsiz kenarlarda açıya bakılır",
    "Hard-Surface Unwrap": "Sert Yüzey UV Aç",
    "Mark seams along the cuts, unwrap, and pack the islands with a pixel-accurate "
    "margin -- the whole hard-surface UV pass in one step":
        "Kesimlere dikiş koy, UV'yi aç ve adaları piksel ölçülü payla paketle; bütün "
        "UV işi tek adımda",
    "Angle": "Açı",
    "Unmarked edges this sharp become seams too, so the rule still works on a mesh "
    "that never went through Smart Sharpen":
        "Bu kadar keskin işaretsiz kenarlar da dikiş olur",
    "From Sharp Edges": "Keskin Kenarlardan",
    "Seam along edges marked sharp -- on a Hardflow model that is every boolean cut, "
    "because Smart Sharpen marked them while cutting":
        "Keskin işaretli kenarlara dikiş koy; Hardflow modelinde bütün kesimler "
        "böyledir",
    "From Bevel Weight": "Pah Ağırlığından",
    "Seam along bevel-weighted edges (also set by Smart Sharpen on a cut)":
        "Pah ağırlığı olan kenarlara dikiş koy",
    "From Angle": "Açıdan",
    "Fall back to the dihedral angle on unmarked edges. Turn off for a purely "
    "cut-aware unwrap: only edges Hardflow marked become seams":
        "İşaretsiz kenarlarda açıya bak. Kapalıyken yalnız işaretli kenarlar dikiş olur",
    "Replace Seams": "Dikişleri Değiştir",
    "Clear the existing seams first. Turn off to add to them":
        "Önce var olan dikişleri temizle. Kapalıyken üstüne ekler",
    "Mark Seams First": "Önce Dikişleri İşaretle",
    "Re-mark the cut seams before unwrapping. Turn off to unwrap along the seams "
    "already on the mesh":
        "UV açmadan önce kesim dikişlerini yeniden işaretle. Kapalıyken meshteki "
        "dikişler kullanılır",
    "Pack Islands": "Adaları Paketle",
    "Pack the islands into 0-1 after unwrapping":
        "UV açıldıktan sonra adaları 0-1 alanına paketle",
    "Average Island Scale": "Ada Ölçeğini Eşitle",
    "Even out texel density across islands before packing, so one face is not twice "
    "the resolution of its neighbour":
        "Paketlemeden önce doku yoğunluğunu adalar arasında eşitle",
    "Padding (px)": "Ada Payı (px)",
    "Island padding in PIXELS of the target texture -- what actually stops bleeding "
    "in a bake. Converted to Blender's UV-space margin using the texture size below":
        "Hedef dokunun pikseli cinsinden ada payı; bake sırasında taşmayı bu önler",
    "Angle Based": "Açı Tabanlı",
    "Blender's angle-based unwrap: fewer, cleaner islands -- the right default for "
    "panelled hard-surface forms":
        "Blender'ın açı tabanlı yöntemi: daha az ve temiz ada, panelli sert yüzeyler "
        "için uygun",
    "Conformal": "Konformal",
    "Less distortion on organic shapes, more stretch on flats":
        "Organik biçimlerde daha az bozulma, düzlerde daha çok esneme",

    # --- ui/asset_panel.py ---
    "Assets": "Varlıklar",
    "Place INSERT": "INSERT Yerleştir",
    "Hide collection": "Koleksiyonu gizle",
    "Set a folder with .blend kit parts": ".blend parçalarının olduğu bir klasör seçin",
    "Starter kit (set a folder above for your own)":
        "Hazır set (kendi klasörünüzü yukarıdan seçin)",

    # --- ui/decal_library.py ---
    "Set a library folder with images": "Görsellerin olduğu bir kitaplık klasörü seçin",
    "Starter library (set a folder above for your own)":
        "Hazır kitaplık (kendi klasörünüzü yukarıdan seçin)",

    # --- ui/decal_panel.py ---
    "Place on Surface": "Yüzeye Yerleştir",
    "Depth (Image Decals)": "Derinlik (Görsel Decal'lar)",
    "Create from High-poly": "Yüksek Poligondan Oluştur",
    "Layers": "Katman",
    "No decals placed": "Yerleştirilmiş decal yok",

    # --- ui/keys.py ---
    "Result": "Sonuç",
    "Type a number": "Sayı yazın",
    "Exact value, with a unit if you like: 5mm":
        "Kesin değer, isterseniz birimiyle: 5mm",
    "Grid snap": "Izgaraya yakala",
    "Click / Enter": "Tık / Enter",
    "LMB drag": "Sol tuşla sürükle",
    "Draw the shape in one gesture": "Şekli tek harekette çiz",
    "LMB click x2": "Sol tık x2",
    "Corner, then corner": "Bir köşe, sonra öteki köşe",
    "Box, circle, polygon, n-gon": "Kutu, daire, çokgen, düzgün çokgen",
    "Slot, star, arc, vent": "Yuva, yıldız, yay, menfez",
    "Next operation (Shift = previous)": "Sonraki işlem (Shift = önceki)",
    "Exact size, with a unit if you like: 5mm": "Kesin ölçü, isterseniz birimiyle: 5mm",
    "[ ] / Shift+Wheel": "[ ] / Shift+Tekerlek",
    "Sides, arc sweep or vent slats": "Kenar, yay açısı ya da menfez sayısı",
    "Close the polygon": "Çokgeni kapat",
    "Undo the last point": "Son noktayı geri al",
    "Repeat the previous shape": "Önceki şekli tekrarla",
    "Move, then click": "Oynat, sonra tıkla",
    "Set the depth": "Derinliği ayarla",
    "Click at once / T": "Hemen tıkla / T",
    "Cut all the way through": "Boydan boya kes",
    "Exact depth": "Kesin derinlik",
    "Last depth again": "Son derinliği yeniden kullan",
    "Step the depth (Shift = fine)": "Derinliği adımla (Shift = ince)",
    "Back to the shape": "Şekle geri dön",
    "Left / Right": "Sol / Sağ ok",
    "Drawing plane": "Çizim düzlemi",
    "Shift+Left / Right": "Shift+Sol / Sağ ok",
    "Rotate the grid": "Izgarayı döndür",
    "Vertex and edge snap": "Köşe ve kenara yakala",
    "Ctrl (held)": "Ctrl (basılı)",
    "Force grid snap": "Izgaraya zorla yakala",
    "Shift (held)": "Shift (basılı)",
    "Lock to angle steps": "Açı adımlarına kilitle",
    "Grid density": "Izgara sıklığı",
    "Set or clear the grid origin": "Izgara merkezini koy ya da kaldır",
    "Array count": "Dizi sayısı",
    "Array axis (X, Y, Z, radial)": "Dizi ekseni (X, Y, Z, radyal)",
    "Mirror axis": "Ayna ekseni",
    "Bevel the cut edge": "Kesim kenarını pahla",
    "Bevelled cutter": "Pahlı kesici",
    "Straight or perspective cut": "Düz ya da perspektif kesim",
    "Live or permanent cut": "Canlı ya da kalıcı kesim",
    "Preview the boolean": "Boolean'ı önizle",
    "Save these settings as defaults": "Bu ayarları varsayılan yap",
    "Click an edge": "Bir kenara tıkla",
    "Insert the loop across it": "Enine bir döngü ekle",
    "Mouse": "Fare",
    "Slide a single loop": "Tek döngüyü kaydır",
    "[ ] / Type a number": "[ ] / Sayı yazın",
    "Number of loops": "Döngü sayısı",
    "LMB click": "Sol tık",
    "Place a point": "Nokta koy",
    "Draw freehand": "Serbest çiz",
    "Clearance from the surface": "Yüzeyden boşluk",
    "Shift+Wheel": "Shift+Tekerlek",
    "Cable sag or slack": "Kablo sarkması ya da bolluğu",
    "Surface snap": "Yüzeye yakala",
    "Follow the surface": "Yüzeyi izle",
    "Smooth path": "Yumuşak yol",
    "Next cross-section": "Sonraki kesit",
    "Hang the cable with gravity": "Kabloyu yerçekimiyle as",
    "Click a face": "Bir yüze tıkla",
    "Pick it, then move the mouse": "Seç, sonra fareyi oynat",
    "Keep the starting face (copy)": "Başlangıç yüzünü bırak (kopya)",
    "Cut inward as a clean boolean": "İçe doğru temiz boolean kes",
    "Last distance again": "Son mesafeyi yeniden kullan",
    "Go on to push or pull the inner face": "İç yüzü itip çekmeye geç",
    "Last thickness again": "Son kalınlığı yeniden kullan",
    "Whole edge loop": "Bütün kenar döngüsü",
    "Smart bevel: adds support loops": "Akıllı pah: destek döngüleri ekler",
    "Last width again": "Son genişliği yeniden kullan",

    # --- ui/menu.py ---
    "Boolean": "Boolean",
    "Cut Presets": "Kesim Ön Ayarları",
    "Remove Preset": "Ön Ayarı Sil",
    "Make (Union)": "Birleştir (Union)",
    "Join (Add Solid)": "Ekle (Ayrı Katı)",
    "Knife (Score)": "Bıçak (Çizik)",
    "Polyline Trim": "Çoklu Çizgiyle Kes",
    "Polyline Add": "Çoklu Çizgiyle Ekle",
    "Circle Cut": "Daire Kes",
    "N-gon Cut": "Düzgün Çokgen Kes",
    "Slot Cut": "Yuva Kes",
    "Star Cut": "Yıldız Kes",
    "Arc Cut": "Yay Kes",
    "Vent Cut": "Menfez Kes",
    "Construction Grid": "Yapı Izgarası",
    "Guide Line": "Kılavuz Çizgi",
    "Loft / Bridge": "Loft / Köprü",
    "Panel Line (Edit)": "Panel Çizgisi (Düzenleme)",
    "Extract Cutter (Edit)": "Kesici Çıkar (Düzenleme)",
    "Mirror (Alt+X)": "Ayna (Alt+X)",
    "Copy Material": "Malzeme Kopyala",
    "Edge Weight (Edit)": "Kenar Ağırlığı (Düzenleme)",
    "Cable / Rope": "Kablo / Halat",
    "Sweep (Follow Me)": "Süpürme (Yolu İzle)",
    "Detail Along Path": "Yol Boyunca Ayrıntı",
    "Surface: Two Rails": "Yüzey: İki Ray",
    "Place INSERT...": "INSERT Yerleştir...",
    "Material INSERT...": "Malzeme INSERT'i...",
    "Export INSERT...": "INSERT Dışa Aktar...",
    "Edge Weight": "Kenar Ağırlığı",
    "Draw on These Edges": "Bu Kenarlarda Çiz",
    "Place Image...": "Görsel Yerleştir...",
    "Load Trim Sheet...": "Trim Sheet Yükle...",
    "Trim Sheet Editor...": "Trim Sheet Düzenleyici...",
    "Match to Surface": "Yüzeyle Eşleştir",
    "Auto-cut to Surface": "Yüzeye Göre Kırp",
    "Transfer to Surface": "Yüzeye Taşı",
    "Atlas Decals": "Decal'ları Atlasla",
    "Save your own from a live cut": "Canlı bir kesimden kendinizinkini kaydedin",
    "Pie Menu": "Pasta Menü",
    "Draw / Cut": "Çiz / Kes",

    # --- ui/panel.py ---
    "Cuts": "Kesimler",
    "Game-Ready": "Oyuna Hazır",
    "Settings": "Ayarlar",
    "Boolean DIFFERENCE -- carve the drawn shape out": "Çizilen şekli oy",
    "Slice the object in two along the drawn shape":
        "Nesneyi çizilen şekil boyunca ikiye böl",
    "Keep only what's inside the drawn volume": "Yalnız çizilen hacmin içini tut",
    "Score the surface only (zero-depth cut)": "Yalnız yüzeyi çiz (derinliksiz)",
    "The default plane from the preferences": "Tercihlerdeki varsayılan düzlem",
    "Perpendicular to the view": "Bakışa dik",
    "Aligned to the selected edges (Edit Mode)":
        "Seçili kenarlara hizalı (Düzenleme Kipi)",
    "Draw Mode": "Çizim İşlemi",
    "Boolean operation the Draw tool performs; pick it once here, then click any "
    "shape to draw with it":
        "Çiz aracının yapacağı işlem; bir kez seçin, sonra bir şekle tıklayıp çizin",
    "Draw Shape": "Çizim Şekli",
    "Shape the toolbar's Draw tool starts with":
        "Araç çubuğundaki Çiz aracının başladığı şekil",
    "Draw Plane": "Çizim Düzlemi",
    "Plane the toolbar's Draw tool draws on":
        "Araç çubuğundaki Çiz aracının çizdiği düzlem",
    "Profile Object": "Profil Nesnesi",
    "CUSTOM cross-section for Pipe/Sweep: a flat mesh outline (its boundary is swept "
    "as a solid) or a curve (native non-destructive bevel profile). P cycles onto "
    "CUSTOM while drawing once this is set":
        "Boru ve Süpürme için özel kesit: düz bir meshin sınırı ya da bir eğri. "
        "Seçilince P çizerken bu kesite de uğrar",
    "Detail Object": "Ayrıntı Nesnesi",
    "Mesh repeated along the active curve by Detail Along Path (Array Fit-Curve + "
    "Curve deform, non-destructive)":
        "Yol Boyunca Ayrıntı'nın aktif eğri boyunca tekrarladığı mesh",
    "1.  Select a mesh (Object Mode)": "1.  Bir mesh seçin (Nesne Kipi)",
    "2.  Click a shape below and draw it on the mesh":
        "2.  Aşağıdan bir şekle tıklayıp meshin üstüne çizin",
    "3.  Move the mouse for the depth, click to cut":
        "3.  Derinlik için fareyi oynatın, tıklayınca keser",
    "Many cuts? Toolbar (T) ▸ Hardflow Draw Cut stays on":
        "Çok kesim mi var? Araç çubuğu (T) ▸ Hardflow Çiz açık kalır",
    "Bisect+Mirror": "Böl+Aynala",
    "Global": "Genel",
    "Pie menu": "Pasta menü",
    "Knife a polygon": "Çokgenle çizik at",
    "Mirror (view axis, visible half)": "Ayna (bakış ekseni, görünen yarı)",
    "All keys of the running tool": "Çalışan aracın tüm tuşları",
    "Direct modeling": "Doğrudan modelleme",
    "Drag a face along its normal": "Bir yüzü normali boyunca sürükle",
    "Inset a face border (E = extrude)": "Yüzün kenarını içe al (E = uzat)",
    "Bevel an edge, no Edit Mode": "Düzenleme Kipi olmadan kenar pahla",
    "Insert an edge loop": "Bir kenar döngüsü ekle",
    "Rebind keys in Preferences ▸ Shortcuts":
        "Tuşları Tercihler ▸ Kısayollar'dan değiştirin",
    "Always-On Gizmos": "Hep Açık Gizmolar",
    "Bevel Width (Object Mode)": "Pah Genişliği (Nesne Kipi)",
    "Mirror Axes (Object Mode)": "Ayna Eksenleri (Nesne Kipi)",
    "Push/Pull (Edit Mode faces)": "İt/Çek (Düzenleme, yüzler)",
    "Offset Ring (Edit Mode faces)": "Ofset Halkası (Düzenleme, yüzler)",
    "Loop Slide (Edit Mode edges)": "Döngü Kaydır (Düzenleme, kenarlar)",
    "Or pick a Hardflow tool in the toolbar (T)":
        "Ya da araç çubuğundan (T) bir Hardflow aracı seçin",
    "Seams": "Dikişler",
    "Bake High>Low": "Bake Yüksek>Düşük",
    "Cage": "Kafes",
    "Snap (all draw tools)": "Yakalama (tüm çizim araçları)",
    "Preview Colors": "Önizleme Renkleri",
    "Defaults for the next boolean draw": "Sonraki kesimin varsayılanları",
    "Live keys while drawing": "Çizerken canlı tuşlar",
    "−/=  inset       ,/.  rotate": "−/=  iç ofset       ,/.  döndür",
    "A/D  array (D: X/Y/Z/Radial)   B/C  bevel":
        "A/D  dizi (D: X/Y/Z/Radyal)   B/C  pah",
    "J  preview     H  origin (radial pivot)": "J  önizleme     H  merkez (radyal)",
    "Topology & Shading": "Topoloji & Gölgeleme",
    "Sort (Hard-Surface Order)": "Sırala (Sert Yüzey Sırası)",
    "No active mesh: shapes become new solids":
        "Aktif mesh yok: şekiller yeni katı olur",
    "Pie (Alt+Q)": "Pasta (Alt+Q)",
    "Detail": "Ayrıntı",
    "Gizmos unavailable": "Gizmolar kullanılamıyor",
    "Run the audit on a selected mesh": "Seçili bir meshte denetimi çalıştırın",
    "No modifiers on the active object": "Aktif nesnede değiştirici yok",
    "Apply Cutters (Bake)": "Kesicileri Uygula (Kalıcı)",
    "No stashed cutters": "Saklanan kesici yok",
    "Set cuts to Live to keep them editable":
        "Düzenlenebilir kalmaları için kesimleri Canlı yapın",
    "Detail needs an active curve": "Ayrıntı için aktif bir eğri gerekir",

    # --- ui/pie.py ---
    "Boolean ▸": "Boolean ▸",
    "Build ▸": "İnşa ▸",
    "Edit ▸": "Düzenle ▸",
    "Curves ▸": "Eğriler ▸",
    "◂ Back": "◂ Geri",
    "Boolean (Sel)": "Boolean (Seçili)",
    "Knife Polygon": "Çokgen Bıçak",

    # --- ui/shelf.py ---
    "Place the clicked asset on the surface under the cursor: an image becomes a "
    "decal, an object becomes an INSERT":
        "Tıklanan varlığı imlecin altındaki yüzeye yerleştir: görsel decal olur, "
        "nesne INSERT olur",

    # --- ui/trim_panel.py ---
    "Load Sheet…": "Sayfa Yükle…",
    "Open Editor": "Düzenleyiciyi Aç",
    "From Grid": "Izgaradan",
    "Remove Background…": "Arka Planı Kaldır…",
    "Pick or load a trim-sheet image": "Bir trim sheet görseli seçin ya da yükleyin",
    "No regions yet — Open Editor to cut": "Bölge yok — kesmek için Düzenleyiciyi Açın",

    # --- ui/widgets.py ---
    "Cutter mesh was edited by hand": "Kesicinin meshi elle düzenlenmiş",
    "Not a valid shape": "Geçerli bir şekil değil",

    # --- gizmos/__init__.py ---
    "Draw the Hardflow gizmos on the active object without switching to a tool":
        "Araç değiştirmeden Hardflow gizmolarını aktif nesnede göster",
    "Move": "Taşı",
    "Rotate": "Döndür",
    "Object Mode: drag to set the HF_Bevel modifier width":
        "Nesne Kipi: HF_Bevel genişliği için sürükleyin",
    "Edit Mode: drag the selected faces along their normal":
        "Düzenleme Kipi: seçili yüzleri normalleri boyunca sürükleyin",
    "Object Mode: click an axis plane to mirror across it (adds / updates the "
    "managed HF_Mirror modifier)":
        "Nesne Kipi: aynalamak için bir eksen düzlemine tıklayın (HF_Mirror eklenir "
        "ya da güncellenir)",
    "Edit Mode: drag the ring inward to inset the selected face border":
        "Düzenleme Kipi: seçili yüzün kenarını içe almak için halkayı içe sürükleyin",
    "Loop Slide": "Döngü Kaydır",
    "Edit Mode: drag to slide the selected edge loop (Blender's Edge Slide)":
        "Düzenleme Kipi: seçili kenar döngüsünü kaydırmak için sürükleyin",

    # --- gizmos/groups.py ---
    "Hardflow Gizmos": "Hardflow Gizmoları",
    "Hardflow Move": "Hardflow Taşı",
    "Hardflow Rotate": "Hardflow Döndür",
    "Hardflow Scale": "Hardflow Ölçekle",
    "Hardflow Bevel": "Hardflow Pah",
    "Hardflow Loop Slide": "Hardflow Döngü Kaydır",

    # --- gizmos/tools.py ---
    "Hardflow Draw Cut": "Hardflow Çiz",
    "Draw a shape on the surface and boolean it into the mesh (mode from the N-panel "
    "Mode dropdown)":
        "Yüzeye bir şekil çiz ve meshe boolean uygula (işlem, şekil ve düzlem "
        "üstteki araç ayarlarında)",
    "Move the active object with the Hardflow gizmo":
        "Aktif nesneyi Hardflow gizmosuyla taşı",
    "Rotate the active object with the Hardflow gizmo":
        "Aktif nesneyi Hardflow gizmosuyla döndür",
    "Scale the active object with the Hardflow gizmo":
        "Aktif nesneyi Hardflow gizmosuyla ölçekle",
    "Drag the gizmo to set the HF_Bevel width (adds it if absent)":
        "HF_Bevel genişliği için gizmoyu sürükleyin (yoksa eklenir)",
    "Hover a face and drag along its normal (Push/Pull)":
        "Bir yüzün üstüne gelip normali boyunca sürükleyin",
    "Click an axis plane to mirror the object across it":
        "Nesneyi aynalamak için bir eksen düzlemine tıklayın",
    "Drag the ring inward to inset the selected face border":
        "Seçili yüzün kenarını içe almak için halkayı içe sürükleyin",
    "Drag the handle to slide the selected edge loop":
        "Seçili kenar döngüsünü kaydırmak için tutamacı sürükleyin",
    "Drag the gizmo to extrude the selected faces along their normal":
        "Seçili yüzleri normalleri boyunca uzatmak için gizmoyu sürükleyin",

    # --- core/presets.py ---
    "M3 Screw Hole": "M3 Vida Deliği",
    "M4 Screw Hole": "M4 Vida Deliği",
    "M5 Screw Hole": "M5 Vida Deliği",
    "M6 Screw Hole": "M6 Vida Deliği",
    "M8 Screw Hole": "M8 Vida Deliği",
    "M6 Nut Pocket": "M6 Somun Yuvası",
    "Slot 30 x 8 mm": "Yuva 30 x 8 mm",
    "Rounded Pocket 40 x 20 mm": "Yuvarlak Köşeli Cep 40 x 20 mm",
    "Bevelled Pocket 40 x 20 mm": "Pahlı Cep 40 x 20 mm",
    "Vent 60 x 40 mm": "Menfez 60 x 40 mm",

    # --- HUD states and key list ---
    "Main edge set": "Ana kenar seçili",
    "Grid origin set": "Izgara merkezi konuldu",
    "Bevelled edge": "Pahlı kenar",
    "Boolean preview": "Boolean önizleme",
    "Perspective cut": "Perspektif kesim",
    "clean cut when applied": "uygulayınca temiz kesim",
    "open mesh: plain extrude": "açık mesh: düz uzatma",
    "no clean cut here": "burada temiz kesim yok",
    "cut failed: plain extrude": "kesim olmadı: düz uzatma",
    "Inset the outline": "Şekli içe ya da dışa al",
    "Rotate in the plane": "Düzlemde döndür",
    "How tightly the support loops sit": "Destek döngülerinin sıkılığı",
}

# Blender's catalog format: {locale: {(msgctxt, msgid): msgstr}}. Panel text,
# property names and descriptions are looked up under "*"; an operator's name and
# the text of its buttons under "Operator". Every string goes in both, since the
# same word is used on a button and in a label.
_CONTEXTS = ("*", "Operator")

TRANSLATIONS = {
    "tr_TR": {(ctx, src): dst for src, dst in _TR.items()
              for ctx in _CONTEXTS},
}


def tr(text):
    """`text` in the interface language, for what Blender does not translate by
    itself: text drawn in the viewport and strings filled in by code (translate
    the template, then fill it)."""
    return bpy.app.translations.pgettext_iface(text)


# A stable, unique registration key (Blender raises if the same key is registered
# twice, so register() clears a stale one first).
_KEY = "hardflow"


def register():
    try:
        bpy.app.translations.unregister(_KEY)   # drop a stale catalog if any
    except Exception:
        pass
    try:
        bpy.app.translations.register(_KEY, TRANSLATIONS)
    except Exception as ex:   # never let an i18n hiccup strand the add-on
        print("Hardflow: translations not registered (%s)" % ex)


def unregister():
    try:
        bpy.app.translations.unregister(_KEY)
    except Exception:
        pass
