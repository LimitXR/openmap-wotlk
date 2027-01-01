-- The interface's look (upstream's Map/Panel.lua): bronze edges, icons in the action buttons' frame, and Blizzard's
-- metal window border as this client has it (UIPanelDialogTemplate's).

local _, ns = ...
local L = ns.L

local Look = {}
ns.Look = Look

local BRONZE, LIT, HEAD = { 0.66, 0.49, 0.28 }, { 1, 0.82, 0.3 }, { 0.96, 0.80, 0.50 }
Look.BRONZE, Look.LIT, Look.HEAD = BRONZE, LIT, HEAD
local WHITE = "Interface\\Buttons\\WHITE8X8"
-- the other style: ElvUI's, flat and near black with edges of one px, and its own colour for what's lit
local FACE, FILL = { 0.06, 0.06, 0.07, 0.94 }, { 0.10, 0.10, 0.115, 1 }
Look.FACE, Look.FILL, Look.ACCENT = FACE, FILL, { 0.99, 0.48, 0.17 }
Look.BOX = { bgFile = WHITE, edgeFile = WHITE, edgeSize = 1 }
local METAL = "Interface\\PaperDollInfoFrame\\UI-GearManager-Border"
Look.FONT = STANDARD_TEXT_FONT

function Look.Icon(name) return { texture = "Interface\\Icons\\" .. name, square = true } end
Look.OPENMAP = { texture = "Interface\\Icons\\INV_Misc_Map02", square = true }

function Look.Size(region, w, h)
	region:SetWidth(w)
	region:SetHeight(h or w)
end

function Look.Show(region, on) if on then region:Show() else region:Hide() end end

local function Piece(f, layer, file, l, r, t, b)
	local tex = f:CreateTexture(nil, layer)
	tex:SetTexture(file)
	if l then tex:SetTexCoord(l, r, t, b) end
	return tex
end

--------------------------------------------------------------------------------
-- the style: "forever", WoW Forever's, or "dark", for those with ElvUI or HUI. It can be changed with the map open
--------------------------------------------------------------------------------
local dressed, dark = {}, false
-- fn(dark) now, and whenever the style changes
function Look.Dress(fn)
	dressed[#dressed + 1] = fn
	fn(dark)
end
function Look.IsDark() return dark end

-- the colour they've chosen in ElvUI, or HUI's
local function Accent()
	local hui, elv = _G.HUI, _G.ElvUI
	local c = type(hui) == "table" and hui.accent
	if not c and type(elv) == "table" then c = type(elv[1]) == "table" and type(elv[1].media) == "table" and elv[1].media.rgbvaluecolor end
	if type(c) ~= "table" then return end
	local r, g, b = c[1] or c.r, c[2] or c.g, c[3] or c.b
	if ns.IsNumber(r, 0, 1) and ns.IsNumber(g, 0, 1) and ns.IsNumber(b, 0, 1) then return r, g, b end
end

local OWN = { { unpack(BRONZE) }, { unpack(LIT) }, { unpack(HEAD) } }
local function Restyle()
	dark = ns.Get("style") == "dark"
	local r, g, b = Accent()
	if r then Look.ACCENT[1], Look.ACCENT[2], Look.ACCENT[3] = r, g, b end
	local colours = dark and { { 0, 0, 0 }, Look.ACCENT, { 0.95, 0.95, 0.95 } } or OWN
	for i, into in ipairs({ BRONZE, LIT, HEAD }) do into[1], into[2], into[3] = unpack(colours[i], 1, 3) end
	for _, fn in ipairs(dressed) do fn(dark) end
end
ns.OnLoaded(Restyle)
ns.OnSetting("style", Restyle)

-- a frame's backdrop in each style; own: Forever's (or none), with its fill's and edge's colours
function Look.Backdrop(f, own, fill, edge, darkFill)
	Look.Dress(function(dark)
		f:SetBackdrop(dark and Look.BOX or own)
		if dark then
			f:SetBackdropColor(unpack(darkFill or FILL))
			f:SetBackdropBorderColor(0, 0, 0, 1)
		elseif own then
			f:SetBackdropColor(unpack(fill))
			f:SetBackdropBorderColor(unpack(edge))
		end
	end)
end

-- the pictures a button has of its own, there or not
function Look.Faces(b, on)
	for _, get in ipairs({ "GetNormalTexture", "GetPushedTexture", "GetDisabledTexture", "GetHighlightTexture" }) do
		local tex = b[get](b)
		if tex then tex:SetAlpha(on and 1 or 0) end
	end
end

-- a button of the game's, and flat in the dark style
function Look.Button(b)
	Look.Backdrop(b)
	Look.Dress(function(dark) Look.Faces(b, not dark) end)
	b:HookScript("OnEnter", function() if dark then b:SetBackdropBorderColor(unpack(Look.ACCENT)) end end)
	b:HookScript("OnLeave", function() if dark then b:SetBackdropBorderColor(0, 0, 0, 1) end end)
end

-- the game's X, or a plain one
function Look.Close(b)
	local x = Look.Text(b, "GameFontHighlight", "X")
	x:SetPoint("CENTER", b, "CENTER", 0, 0)
	Look.Dress(function(dark)
		Look.Faces(b, not dark)
		Look.Show(x, dark)
	end)
	b:HookScript("OnEnter", function() x:SetTextColor(unpack(Look.ACCENT)) end)
	b:HookScript("OnLeave", function() x:SetTextColor(1, 1, 1) end)
end

-- where the mouse is, in a list
function Look.Hover(b)
	local file = "Interface\\QuestFrame\\UI-QuestTitleHighlight"
	b:SetHighlightTexture(file, "ADD")
	Look.Dress(function(dark)
		local tex = b:GetHighlightTexture()
		tex:SetTexture(dark and WHITE or file)
		tex:SetVertexColor(1, 1, 1, dark and 0.08 or 1)
	end)
end

-- an edit box of the game's (InputBoxTemplate, by its name)
function Look.Field(box)
	local edge, fill = box:CreateTexture(nil, "BACKGROUND"), box:CreateTexture(nil, "BORDER")
	for i, tex in ipairs({ edge, fill }) do
		tex:SetTexture(WHITE)
		tex:SetPoint("TOPLEFT", box, "TOPLEFT", -6 + (i - 1), 1 - i)
		tex:SetPoint("BOTTOMRIGHT", box, "BOTTOMRIGHT", 1 - i, i - 1)
	end
	edge:SetVertexColor(0, 0, 0)
	fill:SetVertexColor(unpack(FILL))
	Look.Dress(function(dark)
		for _, part in ipairs({ "Left", "Middle", "Right" }) do Look.Show(_G[box:GetName() .. part], not dark) end
		Look.Show(edge, dark)
		Look.Show(fill, dark)
	end)
end

-- the border round f, its title bar 24 px high, over what's in f; the frame it's on
function Look.Metal(f)
	local bar = Piece(f, "BACKGROUND", "Interface\\PaperDollInfoFrame\\UI-GearManager-Title-Background")
	bar:SetVertexColor(0.62, 0.44, 0.30)
	bar:SetPoint("TOPLEFT", f, "TOPLEFT", 8, -7)
	bar:SetPoint("BOTTOMRIGHT", f, "TOPRIGHT", -8, -24)
	local edge = CreateFrame("Frame", nil, f)
	edge:SetAllPoints(f)
	local parts = { bar }
	local function Edge(l, r)
		local tex = Piece(edge, "OVERLAY", METAL, l, r, 0, 1)
		tex:SetVertexColor(1, 0.72, 0.46)        -- (Forever's windows are edged in copper)
		parts[#parts + 1] = tex
		return tex
	end
	local function Corner(point, l, r)
		local tex = Edge(l, r)
		Look.Size(tex, 64)
		tex:SetPoint(point, edge, point, 0, 0)
		return tex
	end
	local tl, tr = Corner("TOPLEFT", 0.501953125, 0.625), Corner("TOPRIGHT", 0.625, 0.75)
	local bl, br = Corner("BOTTOMLEFT", 0.751953125, 0.875), Corner("BOTTOMRIGHT", 0.875, 1)
	local function Side(l, r, from, fromPoint, to, toPoint, point1, point2)
		local tex = Edge(l, r)
		Look.Size(tex, 64)
		tex:SetPoint(point1, from, fromPoint, 0, 0)
		tex:SetPoint(point2, to, toPoint, 0, 0)
	end
	Side(0.25, 0.369140625, tl, "TOPRIGHT", tr, "BOTTOMLEFT", "TOPLEFT", "BOTTOMRIGHT")
	Side(0.376953125, 0.498046875, bl, "TOPRIGHT", br, "BOTTOMLEFT", "TOPLEFT", "BOTTOMRIGHT")
	Side(0.001953125, 0.125, tl, "BOTTOMLEFT", bl, "TOPRIGHT", "TOPLEFT", "BOTTOMRIGHT")
	Side(0.1171875, 0.2421875, tr, "BOTTOMLEFT", br, "TOPRIGHT", "TOPLEFT", "BOTTOMRIGHT")
	Look.Dress(function(dark)
		for _, tex in ipairs(parts) do Look.Show(tex, not dark) end
		edge:SetBackdrop(dark and { edgeFile = WHITE, edgeSize = 1 } or nil)
		if dark then edge:SetBackdropBorderColor(0, 0, 0, 1) end
	end)
	return edge
end

-- dark weathered paper over all of f, from `top` down (the original's darkened rock isn't in this client); in the dark
-- style, one colour. fn(on): whether it's there past its first `short` px
function Look.Ground(f, top)
	local function Over(tex)
		tex:SetPoint("TOPLEFT", f, "TOPLEFT", 7, -top)
		tex:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", -7, 8)
		return tex
	end
	local parts = { Over(Piece(f, "BACKGROUND", WHITE)), Over(Piece(f, "BORDER", "Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal-Desaturated")) }
	parts[1]:SetVertexColor(0.05, 0.045, 0.04)
	parts[2]:SetVertexColor(0.42, 0.37, 0.32, 0.9)
	local plain = Piece(f, "BACKGROUND", WHITE)
	plain:SetVertexColor(unpack(FACE))
	plain:SetPoint("TOPLEFT", f, "TOPLEFT", 0, 0)
	plain:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", 0, 0)
	Look.Dress(function(dark)
		for _, tex in ipairs(parts) do Look.Show(tex, not dark) end
		Look.Show(plain, dark)
	end)
	local whole = true
	return function(on, short)
		if on == whole then return end
		whole = on
		for i, tex in ipairs({ parts[1], parts[2], plain }) do
			local side = i == 3 and 0 or 7
			tex:ClearAllPoints()
			tex:SetPoint("TOPLEFT", f, "TOPLEFT", side, i == 3 and 0 or -top)
			if on then
				tex:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", -side, i == 3 and 0 or 8)
			else
				tex:SetPoint("BOTTOMRIGHT", f, "TOPRIGHT", -side, -short)
			end
		end
	end
end

-- a thin bronze rule
function Look.Rule(parent)
	local tex = Piece(parent, "ARTWORK", WHITE)
	Look.Dress(function(dark) tex:SetVertexColor(BRONZE[1], BRONZE[2], BRONZE[3], dark and 1 or 0.5) end)
	tex:SetHeight(1)
	return tex
end

function Look.Text(parent, font, text)
	local fs = parent:CreateFontString(nil, "OVERLAY", font)
	fs:SetJustifyH("LEFT")
	if text then fs:SetText(text) end
	return fs
end

-- the keys in gold in a tooltip's line, the text before its colon
function Look.Keys(line)
	local key, rest = line:match("^(.-)(:.*)$")
	return key and "|cffffd100" .. key .. "|r" .. rest or line
end

-- each line { text, r, g, b }, or a text alone
function Look.Tip(owner, anchor, title, ...)
	GameTooltip:SetOwner(owner, anchor)
	GameTooltip:AddLine(title, LIT[1], LIT[2], 0)
	for i = 1, select("#", ...) do
		local line = select(i, ...)
		if type(line) == "string" then line = { line } end
		if line then GameTooltip:AddLine(line[1], line[2] or 1, line[3] or 1, line[4] or 1, 1) end
	end
	GameTooltip:Show()
end
function Look.NoTip() GameTooltip:Hide() end

--------------------------------------------------------------------------------
-- icons and tiles
--------------------------------------------------------------------------------
-- a picture in the action button's slot, `size` px square; it's placed by icon.slot
function Look.Framed(owner, size)
	local slot = Piece(owner, "BACKGROUND", WHITE)
	slot:SetVertexColor(0, 0, 0, 0.6)
	Look.Size(slot, size)
	local icon = owner:CreateTexture(nil, "ARTWORK")
	icon:SetPoint("CENTER", slot, "CENTER", 0, 0)
	icon.slot, icon.size = slot, size
	local border = Piece(owner, "OVERLAY", "Interface\\Buttons\\UI-Quickslot2")
	border:SetPoint("CENTER", slot, "CENTER", 0, 0)
	Look.Size(border, size * 64 / 36)
	icon.border = border
	Look.Dress(function(dark)
		Look.Show(border, not dark)
		slot:SetVertexColor(0, 0, 0, dark and 1 or 0.6)
		Look.Size(slot, dark and size + 2 or size)
	end)
	return icon
end

function Look.SetIcon(icon, look)
	icon:SetTexture(look.texture)
	if look.square then icon:SetTexCoord(0.08, 0.92, 0.08, 0.92) else icon:SetTexCoord(unpack(look.coord or { 0, 1, 0, 1 })) end
	if icon.size then Look.Size(icon, look.square and icon.size or math.floor(icon.size * (look.scale or 0.78) + 0.5)) end
end

-- on: glowing, off: greyed, nil: neither
function Look.Light(b, state)
	if b.boxed then
		local c = state == "on" and LIT or BRONZE
		b:SetBackdropBorderColor(c[1], c[2], c[3], 1)
	end
	Look.Show(b.glow, state == "on")
	b.icon:SetDesaturated(state == "off" and 1 or nil)
	b.icon:SetAlpha(state == "off" and 0.55 or 1)
end

-- an action's tile: a dark face with a bronze edge, its icon at the top and its name under it
function Look.Tile(parent, w, h, iconSize)
	local b = CreateFrame("Button", nil, parent)
	Look.Size(b, w, h)
	b.boxed = true
	Look.Backdrop(b, Look.BOX, { 0.08, 0.06, 0.04, 0.92 }, BRONZE)
	b.icon = Look.Framed(b, iconSize)
	Look.Hover(b)
	b.glow = Piece(b, "OVERLAY", "Interface\\Buttons\\CheckButtonHilight")
	b.glow:SetAllPoints(b.icon.slot)
	b.glow:SetBlendMode("ADD")
	b.label = Look.Text(b, "GameFontHighlightSmall")
	b.label:SetJustifyH("CENTER")
	b.label:SetPoint("TOP", b.icon.slot, "BOTTOM", 0, -4)
	b.label:SetWidth(w - 6)
	-- the icon and its name in the middle, whether that takes one line or two
	function b:Name(text)
		self.label:SetText(text)
		local lines = self.label:GetStringWidth() > w - 6 and 2 or 1
		self.icon.slot:SetPoint("TOP", self, "TOP", 0, -math.max(5, math.floor((h - self.icon.slot:GetHeight() - 4 - lines * 11) / 2)))
	end
	b:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	b:SetScript("OnMouseDown", function() b.icon:SetVertexColor(0.75, 0.75, 0.75) end)
	b:SetScript("OnMouseUp", function() b.icon:SetVertexColor(1, 1, 1) end)
	return b
end

-- a tab on the map's right edge: the spellbook's, turned to point at the map
function Look.EdgeTab(parent, size)
	local b = CreateFrame("Button", nil, parent)
	Look.Size(b, size)
	local art = Piece(b, "BACKGROUND", "Interface\\SpellBook\\SpellBook-SkillLineTab", 1, 0, 0, 1)
	Look.Size(art, size * 2)
	art:SetPoint("TOPRIGHT", b, "TOPRIGHT", size * 3 / 32, size * 11 / 32)
	Look.Backdrop(b)
	Look.Dress(function(dark) Look.Show(art, not dark) end)
	b.icon = b:CreateTexture(nil, "ARTWORK")
	b.icon:SetPoint("CENTER", b, "CENTER", 0, 0)
	b.icon.size = size - 2
	b.glow = Piece(b, "OVERLAY", "Interface\\Buttons\\CheckButtonHilight")
	b.glow:SetAllPoints(b)
	b.glow:SetBlendMode("ADD")
	b:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
	b:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	b:SetScript("OnMouseDown", function() b.icon:SetVertexColor(0.75, 0.75, 0.75) end)
	b:SetScript("OnMouseUp", function() b.icon:SetVertexColor(1, 1, 1) end)
	Look.Light(b, nil)
	return b
end

--------------------------------------------------------------------------------
-- controls
--------------------------------------------------------------------------------
function Look.CheckBox(parent)
	local box = CreateFrame("CheckButton", nil, parent)
	Look.Size(box, 22)
	box:SetNormalTexture("Interface\\Buttons\\UI-CheckBox-Up")
	box:SetPushedTexture("Interface\\Buttons\\UI-CheckBox-Down")
	box:SetHighlightTexture("Interface\\Buttons\\UI-CheckBox-Highlight", "ADD")
	box:SetCheckedTexture("Interface\\Buttons\\UI-CheckBox-Check")
	local edge, fill = Piece(box, "BACKGROUND", WHITE), Piece(box, "BORDER", WHITE)
	edge:SetVertexColor(0.3, 0.3, 0.3)
	fill:SetVertexColor(unpack(FILL))
	for i, tex in ipairs({ edge, fill }) do
		Look.Size(tex, 16 - 2 * i)
		tex:SetPoint("CENTER", box, "CENTER", 0, 0)
	end
	Look.Dress(function(dark)
		Look.Faces(box, not dark)
		Look.Show(edge, dark)
		Look.Show(fill, dark)
	end)
	return box
end

-- a tab of the game's options window: b:Select(on)
function Look.Tab(parent, text)
	local b = CreateFrame("Button", nil, parent)
	b.text = Look.Text(b, "GameFontNormalSmall", text)
	b.text:SetPoint("CENTER", b, "CENTER", 0, -3)
	local w = math.max(84, b.text:GetStringWidth() + 40)
	Look.Size(b, w, 24)
	local left, mid, right = Piece(b, "BORDER", nil), Piece(b, "BORDER", nil), Piece(b, "BORDER", nil)
	for i, tex in ipairs({ left, mid, right }) do
		Look.Size(tex, i == 2 and w - 40 or 20, 24)
		tex:SetPoint("LEFT", b, "LEFT", i == 1 and 0 or i == 2 and 20 or w - 20, 0)
	end
	Look.Hover(b)
	function b:Select(on)
		local file = dark and WHITE or "Interface\\OptionsFrame\\UI-OptionsFrame-" .. (on and "ActiveTab" or "InActiveTab")
		local c = not dark and { 1, 1, 1 } or on and Look.ACCENT or FILL
		for i, tex in ipairs({ left, mid, right }) do
			tex:SetTexture(file)
			tex:SetVertexColor(c[1], c[2], c[3])
			tex:SetTexCoord(i == 1 and 0 or i == 2 and 0.15625 or 0.84375, i == 1 and 0.15625 or i == 2 and 0.84375 or 1, 0, 1)
		end
		if on then self.text:SetTextColor(1, 1, 1) else self.text:SetTextColor(unpack(dark and { 0.75, 0.75, 0.75 } or { 1, 0.82, 0 })) end
	end
	return b
end

-- a slider with its icon and name over it and what it's at: { key, label, icon, lo, hi, step, text = fn(v), tip }.
-- While the mouse holds it the value only shows; it's set on release (Map size would move the slider away from it),
-- but for one with live = fn(held)
function Look.Slider(parent, width, spec)
	local f = CreateFrame("Frame", nil, parent)
	Look.Size(f, width, 46)
	f.key = spec.key
	local icon = f:CreateTexture(nil, "ARTWORK")
	Look.Size(icon, 16)
	icon:SetPoint("TOPLEFT", f, "TOPLEFT", 4, -2)
	Look.SetIcon(icon, spec.icon)
	f.label = Look.Text(f, "GameFontHighlight", spec.label)
	f.label:SetPoint("LEFT", icon, "RIGHT", 6, 0)
	f.value = Look.Text(f, "GameFontNormal")
	f.value:SetPoint("TOPRIGHT", f, "TOPRIGHT", -6, -4)
	local s = CreateFrame("Slider", nil, f)
	f.slider = s
	s:SetOrientation("HORIZONTAL")
	Look.Size(s, width - 12, 16)
	s:SetPoint("TOPLEFT", f, "TOPLEFT", 6, -24)
	local own = { bgFile = "Interface\\Buttons\\UI-SliderBar-Background", edgeFile = "Interface\\Buttons\\UI-SliderBar-Border",
		tile = true, tileSize = 8, edgeSize = 8, insets = { left = 3, right = 3, top = 6, bottom = 6 } }
	Look.Backdrop(s, own, { 1, 1, 1, 1 }, { 1, 1, 1, 1 })
	local thumb = "Interface\\Buttons\\UI-SliderBar-Button-Horizontal"
	s:SetThumbTexture(thumb)
	Look.Dress(function(dark)
		local tex = s:GetThumbTexture()
		tex:SetTexture(dark and WHITE or thumb)
		Look.Size(tex, dark and 10 or 32, dark and 14 or 32)
		tex:SetVertexColor(unpack(dark and Look.ACCENT or { 1, 1, 1 }))
	end)
	s:SetMinMaxValues(spec.lo, spec.hi)
	s:SetValueStep(spec.step)
	local function Snap(v) return math.floor(v / spec.step + 0.5) * spec.step end
	local function Settle()
		local v = math.floor(Snap(s:GetValue()) * 1000 + 0.5) / 1000        -- (no float dust in a saved 0.85)
		if v ~= ns.Get(spec.key) then ns.Set(spec.key, v) end
	end
	local filling
	s:SetScript("OnValueChanged", function(_, v)
		f.value:SetText(spec.text(Snap(v)))
		if not filling and (spec.live or not IsMouseButtonDown("LeftButton")) then Settle() end
	end)
	if spec.live then s:SetScript("OnMouseDown", function() spec.live(true) end) end
	s:SetScript("OnMouseUp", function()
		Settle()
		if spec.live then spec.live(false) end
	end)
	s:SetScript("OnEnter", function() Look.Tip(s, "ANCHOR_TOP", spec.label, spec.tip) end)
	s:SetScript("OnLeave", Look.NoTip)
	function f:Fill()
		filling = true
		s:SetValue(ns.Get(spec.key))
		filling = nil
		self.value:SetText(spec.text(ns.Get(spec.key)))
	end
	return f
end

-- a list that scrolls, with a bar while there's more than fits: list.body holds what's in it; list:Fit(its height)
Look.ARROW = 14                                  -- the room of each of its arrows
-- a list to pick from: Fill({ { text, what's at its right, fn() (nil: it can't be picked), stay = true (it stays open) },
-- ... }, the most in a column) gives its size, and whoever has it places and shows it
function Look.Menu(parent)
	local menu = CreateFrame("Frame", nil, parent)
	menu:EnableMouse(true)
	Look.Backdrop(menu, { bgFile = WHITE,
		edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 } },
		{ 0.05, 0.043, 0.037, 0.97 }, { 0.72, 0.5, 0.32, 1 }, { 0.06, 0.06, 0.07, 0.97 })
	menu:Hide()
	menu.rows = {}
	local function Row(i)
		local row = CreateFrame("Button", nil, menu)
		row:SetHeight(20)
		Look.Hover(row)
		row.text = Look.Text(row, "GameFontNormal")
		row.text:SetPoint("LEFT", row, "LEFT", 5, 0)
		row.more = Look.Text(row, "GameFontHighlightSmall")
		row.more:SetPoint("RIGHT", row, "RIGHT", -5, 0)
		row:SetScript("OnClick", function()
			if not row.go then return end
			if not row.stay then menu:Hide() end
			row.go()
		end)
		menu.rows[i] = row
		return row
	end
	function menu:Fill(items, most)
		local wide = 0
		most = math.max(1, math.min(most or #items, #items))
		for i, item in ipairs(items) do
			local row = self.rows[i] or Row(i)
			row.text:SetText(item[1])
			row.more:SetText(item[2] or "")
			row.go, row.stay = item[3], item.stay
			if item[3] then row.text:SetTextColor(unpack(dark and { 0.95, 0.95, 0.95 } or { 1, 0.82, 0 })) else row.text:SetTextColor(0.5, 0.5, 0.5) end
			wide = math.max(wide, row.text:GetStringWidth() + row.more:GetStringWidth() + 34)
			row:Show()
		end
		for i, row in ipairs(self.rows) do
			row:SetWidth(wide)
			row:ClearAllPoints()
			row:SetPoint("TOPLEFT", menu, "TOPLEFT", 6 + math.floor((i - 1) / most) * wide, -6 - (i - 1) % most * 20)
			if i > #items then row:Hide() end
		end
		local w, h = math.max(1, math.ceil(#items / most)) * wide + 12, most * 20 + 12
		Look.Size(self, w, h)
		return w, h
	end
	return menu
end

function Look.Scroll(parent, w, h)
	local f = CreateFrame("ScrollFrame", nil, parent)
	Look.Size(f, w, h)
	f.body = CreateFrame("Frame", nil, f)
	Look.Size(f.body, w, 1)
	f:SetScrollChild(f.body)
	local bar = CreateFrame("Slider", nil, parent)
	f.bar = bar
	bar:SetOrientation("VERTICAL")
	bar:SetPoint("TOPLEFT", f, "TOPRIGHT", 4, -Look.ARROW)
	Look.Size(bar, 8, h - 2 * Look.ARROW)
	Look.Backdrop(bar, Look.BOX, { 0.02, 0.018, 0.015, 1 }, { 0.20, 0.16, 0.13, 1 })
	-- (a copper bar in a groove between two arrows, as Forever's)
	bar:SetThumbTexture(WHITE)
	local thumb = bar:GetThumbTexture()
	thumb:SetWidth(6)
	Look.Dress(function(dark) thumb:SetVertexColor(unpack(dark and Look.ACCENT or { 0.50, 0.32, 0.20 })) end)
	bar.arrows = {}
	for i, way in ipairs({ "Up", "Down" }) do
		local b = CreateFrame("Button", nil, bar)
		bar.arrows[i] = b
		Look.Size(b, 12)
		b:SetPoint(i == 1 and "BOTTOM" or "TOP", bar, i == 1 and "TOP" or "BOTTOM", 0, i == 1 and 1 or -1)
		local tex = Piece(b, "ARTWORK", "Interface\\Buttons\\Arrow-" .. way .. "-Up")
		tex:SetAllPoints(b)
		tex:SetDesaturated(true)
		Look.Dress(function(dark) tex:SetVertexColor(unpack(dark and { 0.8, 0.8, 0.8 } or { 0.80, 0.62, 0.48 })) end)
		b:SetScript("OnClick", function() bar:SetValue(bar:GetValue() + (i == 1 and -40 or 40)) end)
	end
	bar:SetMinMaxValues(0, 0)
	bar:SetValueStep(1)
	bar:SetValue(0)
	bar:SetScript("OnValueChanged", function(_, v) f:SetVerticalScroll(v) end)
	f:EnableMouseWheel(true)
	f:SetScript("OnMouseWheel", function(_, delta) bar:SetValue(bar:GetValue() - delta * 40) end)
	function f:Fit(height)
		local over = math.max(0, height - self:GetHeight())
		self.body:SetHeight(math.max(1, height))
		local long = math.max(1, self:GetHeight() - 2 * Look.ARROW)
		bar:SetHeight(long)
		thumb:SetHeight(math.max(24, long * math.min(1, self:GetHeight() / math.max(1, height))))
		bar:SetMinMaxValues(0, over)
		bar:SetValue(math.min(over, bar:GetValue()))
		Look.Show(bar, over > 1)
	end
	return f
end
