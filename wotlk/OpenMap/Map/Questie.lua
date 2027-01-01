-- Questie's icons on this map (upstream's Map/QuestieLayer.lua): its quests, and the people and things picked in its own
-- menu, but for those this addon is marking itself (Points.lua, Townsfolk.lua). Questie hangs its own on Blizzard's map; here they're
-- pictures of ours, placed from the list it keeps of them (QuestieCompat.HBDPins, Questie-335). Its frames are
-- only read, never moved or shown; its own tooltip and clicks do what they do there.

local _, ns = ...

local Questie = {}
ns.Questie = Questie

local Window, Look = ns.Window, ns.Look
local EVERY = 1                              -- seconds between looks at its list
local MOST = 400                             -- icons at once
local FROM, FULL = 2.5, 3.5                  -- times the whole map's view they come in at
local SIZE, FAR = 16.5, 0.75                  -- px; ... and how much of that where they come in
local ZONE = 4.2                             -- times it at which one zone fills it, for the icons only a zone's map has
local TOGETHER = 9                           -- px: icons this near share a tooltip

local layer = CreateFrame("Frame", nil, Window.canvas)
layer:SetAllPoints(Window.canvas)
layer:SetFrameLevel(ns.Layers.top + 2)
Questie.layer = layer

local pins, list = {}, {}                    -- the pictures; and { x, y, icon, over = } for each icon Questie has
Questie.pins, Questie.SIZE = pins, SIZE
local pointed                                -- the quest pointed at in the list beside the map

local function Lib() return type(QuestieCompat) == "table" and QuestieCompat or nil end

function Questie.IsHere()
	local lib = Lib()
	return lib and type(lib.HBDPins) == "table" and type(lib.HBDPins.worldmapPins) == "table" and type(lib.UiMapData) == "table" or false
end

-- (its list is only there once it's read its data)
function Questie.IsLoaded()
	for i = 1, GetNumAddOns() do
		local name = GetAddOnInfo(i)
		if name:find("^Questie") and IsAddOnLoaded(i) then return true end
	end
	return false
end

local function Wanted()
	if not (ns.Get("questie") or ns.Get("questiePlaces")) or not Questie.IsHere() then return false end
	local q = _G.Questie
	local profile = type(q) == "table" and type(q.db) == "table" and q.db.profile
	return type(profile) == "table" and profile.enabled ~= false and profile.enableMapIcons ~= false and profile
end

local files                                  -- Questie's map id -> the zone here (the ids are the same)
local function On(maps, id, at)
	local d = maps[id]
	if type(d) ~= "table" or not d[1] or d[1] == 0 or d[2] == 0 then return nil end
	return (d[3] - at.x) / d[1], (d[4] - at.y) / d[2]
end

local function Place(maps, at)
	if not files then
		files = {}
		for name, z in pairs(ns.Zones) do files[z[1]] = name end
	end
	local file = files[at.uiMapID or 0]
	if file then
		local mx, my = On(maps, at.uiMapID, at)
		if mx then return ns.Geometry.FromZone(file, mx, my) end
	end
	-- (no zone given, or one of Questie's maps of a starting area, which is part of a zone here)
	local x, y
	for id, name in pairs(files) do
		if maps[id] and maps[id].instance == at.instanceID then
			local mx, my = On(maps, id, at)
			if mx and mx >= 0 and mx <= 1 and my >= 0 and my <= 1 then
				x, y = ns.Geometry.FromZone(name, mx, my)
				if ns.Geometry.ZoneAt(x, y) == name then return x, y end
			end
		end
	end
	return x, y
end

-- what Questie calls each kind this addon has too (its trades by the game's numbers for them), by the setting for ours
local OURS = { flightMasters = { "Flight Master" }, folk_ammo = { "Ammo" }, folk_repair = { "Repair" }, folk_innkeeper = { "Innkeeper" },
	folk_banker = { "Banker" }, folk_mailbox = { "Mailbox" }, folk_auctioneer = { "Auctioneer" }, folk_stable = { "Stable Master" },
	folk_spirit = { "Spirit Healer" }, folk_class = { "Class Trainer" }, folk_firstaid = { 129 }, folk_blacksmithing = { 164 },
	folk_leatherworking = { 165 }, folk_alchemy = { 171 }, folk_herbalism = { 182 }, folk_cooking = { 185 }, folk_mining = { 186 },
	folk_tailoring = { 197 }, folk_engineering = { 202 }, folk_enchanting = { 333 }, folk_fishing = { 356 }, folk_skinning = { 393 },
	folk_jewelcrafting = { 755 }, folk_inscription = { 773 } }

-- the names of its frames for what's on this map already: the ways into dungeons always are
local function Twice()
	local out = {}
	local ok, kinds = pcall(function() return QuestieLoader:ImportModule("QuestieMap").manualFrames end)
	if not ok or type(kinds) ~= "table" then return out end
	local function Add(kind)
		for _, names in pairs(type(kinds[kind]) == "table" and kinds[kind] or {}) do
			for _, name in pairs(names) do out[name] = true end
		end
	end
	Add("instanceDungeon")
	Add("instanceRaid")
	for key, theirs in pairs(OURS) do
		if ns.Get(key) and (key == "flightMasters" or key == "folk_spirit" or ns.Townsfolk.State() == "read") then Add(theirs[1]) end
	end
	return out
end

-- an icon's place is only worked out again when Questie moves it
local known = setmetatable({}, { __mode = "k" })
local function Read()
	list = {}
	local profile = Wanted()
	if not profile then return end
	local lib, places = Lib(), {}
	local quests, all = ns.Get("questie"), ns.Get("questiePlaces")
	local twice = all and Twice()
	for icon, at in pairs(lib.HBDPins.worldmapPins) do
		local tex, data = icon.texture, icon.data
		local place = data and data.Type == "manual"
		local wanted = quests
		if place then wanted = all and not twice[icon:GetName() or ""] end
		if tex and data and wanted and icon.type ~= "line" and not icon.hidden and tex.a ~= 0 then
			local e = known[icon]
			if not e or e.wx ~= at.x or e.wy ~= at.y or e.map ~= at.uiMapID or e.instance ~= at.instanceID then
				e = { icon = icon, wx = at.x, wy = at.y, map = at.uiMapID, instance = at.instanceID }
				e.x, e.y = Place(lib.UiMapData, at)
				known[icon] = e
			end
			if e.x then
				local kind = data.Type
				e.quest = not place and data.Id or nil
				e.zone = place or (at.worldMapShowFlag or 0) < 2
				e.over = kind == "available" or kind == "complete"
				local into = place and places or list
				into[#into + 1] = e
			end
		end
	end
	-- (the quests first: there's room for so many)
	for _, e in ipairs(places) do list[#list + 1] = e end
end

local function Glow(icon, profile)
	local goal = icon.data.ObjectiveData
	return profile.alwaysGlowMap and type(goal) == "table" and type(goal.Color) == "table" and goal.Color or nil
end

--------------------------------------------------------------------------------
-- the tooltip and clicks: Questie's
--------------------------------------------------------------------------------
local function Near(pin)
	local out = {}
	for _, other in ipairs(pins) do
		if other.shown_ and (other.px - pin.px) ^ 2 + (other.py - pin.py) ^ 2 <= TOGETHER ^ 2 then out[#out + 1] = other.icon end
	end
	return out
end

-- (a pin is another icon's once the map has moved: the one entered is the one to leave)
local function Leave(pin)
	local icon = pin.entered
	if not icon then return end
	pin.entered = nil
	GameTooltip:Hide()
	local fn = icon:GetScript("OnLeave")
	if fn then pcall(fn, icon) end
end

local function Enter(pin)
	Leave(pin)
	local icon = pin.icon
	pin.entered = icon
	local ok = pcall(function()
		QuestieCompat.SetupTooltip(pin)
		QuestieLoader:ImportModule("MapIconTooltip").ShowOnTooltip(icon, GameTooltip, pin, Near(pin))
	end)
	if not ok and icon.data then
		Look.Tip(pin, "ANCHOR_RIGHT", tostring(icon.data.Name or "Questie"))
	end
end

local function Pin(i)
	local pin = CreateFrame("Button", nil, layer)
	pin.glow = pin:CreateTexture(nil, "BACKGROUND")
	pin.glow:SetPoint("CENTER", pin, "CENTER", 0, 0)
	pin.texture = pin:CreateTexture(nil, "ARTWORK")
	pin.texture:SetAllPoints(pin)
	pin.mark = pin:CreateTexture(nil, "OVERLAY")
	pin.mark:SetAllPoints(pin)
	pin:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	pin:SetScript("OnEnter", Enter)
	pin:SetScript("OnLeave", Leave)
	pin:SetScript("OnClick", function(_, button)
		if Window.WasDragged() then return end
		if button == "RightButton" then return Window.Out() end
		local fn = pin.icon:GetScript("OnClick")
		if fn then pcall(fn, pin.icon, button) end
	end)
	-- (the map can be dragged by them too)
	pin:SetScript("OnMouseDown", function(_, button) Window.Press(button) end)
	pin:SetScript("OnMouseUp", function() Window.Release() end)
	pins[i] = pin
	return pin
end

-- how much of their size icons have at a zoom: they grow a little as it comes in
function Questie.Grown(times) return FAR + (1 - FAR) * math.max(0, math.min(1, (times - FROM) / 6)) end

-- its settings' usual size is 0.6
local function Scale(v) return (tonumber(v) or 0.6) / 0.6 end

-- what's asked of a texture or a pin only when it isn't so yet
local function Size(region, size)
	if region.size == size then return end
	region.size = size
	Look.Size(region, size)
end

local held, spare, shown = {}, {}, {}        -- an icon of the list -> the pin that has it; those that have none; the ones in view
local drawing = 0
local LIT = { 1, 0.9, 0.4 }
-- an icon keeps its pin for as long as it's in view: moving the map only moves them
local function Draw()
	local n = 0
	local view = Window.view
	local times = view:Times()
	local alpha = math.max(0, math.min(1, (times - FROM) / (FULL - FROM)))
	local profile = alpha > 0 and #list > 0 and Wanted()
	if profile and profile.hideIconsOnContinents and times < ZONE then profile = nil end
	local size = profile and SIZE * ns.Get("iconSize") * Questie.Grown(times) * Scale(profile.globalScale)
	drawing = drawing + 1
	for _, at in ipairs(profile and list or shown) do
		if not profile or n >= MOST then break end
		local x, y = view:ToScreen(at.x, at.y)
		if (times >= ZONE or not at.zone) and x > -size and y > -size and x < view.w + size and y < view.h + size then
			n = n + 1
			shown[n], at.px, at.py, at.drawing = at, x, y, drawing
		end
	end
	for at, pin in pairs(held) do
		if at.drawing ~= drawing then
			held[at] = nil
			spare[#spare + 1] = pin
			pin.shown_ = false
			Leave(pin)
			pin:Hide()
		end
	end
	local level = layer:GetFrameLevel()      -- (it's raised with the window)
	for i = 1, n do
		local at = shown[i]
		local pin = held[at]
		if not pin then
			pin = table.remove(spare) or Pin(#pins + 1)
			held[at] = pin
			pin:Show()
		end
		local tex, lit = at.icon.texture, pointed and pointed == at.quest
		pin.icon, pin.px, pin.py, pin.shown_ = at.icon, at.px, at.py, true
		local s = size * (lit and 1.35 or 1)
		Size(pin, s)
		pin:SetPoint("CENTER", layer, "TOPLEFT", at.px, -at.py)
		local over = level + (at.over and 2 or 1)
		if pin:GetFrameLevel() ~= over then pin:SetFrameLevel(over) end
		-- (a quest an object or an item starts: Questie draws a gear or a bag, the quest's own mark small in
		-- its corner. Here it's that mark, as any other quest's: its tooltip says what starts it)
		local mine = tex.questBadge and tex.questBadge:GetTexture()
		local file = mine or tex:GetTexture()
		if pin.file ~= file then
			pin.file = file
			pin.texture:SetTexture(file)
		end
		if mine then pin.texture:SetTexCoord(0, 1, 0, 1) else pin.texture:SetTexCoord(tex:GetTexCoord()) end
		-- (in its own colours: the one Questie gives each quest's icons, till they're pointed at, only darkens them)
		local faint = (tex.a or 1) * alpha
		if pin.faint ~= faint then
			pin.faint = faint
			pin.texture:SetVertexColor(1, 1, 1, faint)
		end
		local colour = lit and LIT or not at.over and Glow(at.icon, profile)
		if colour then
			pin.glow:SetTexture(type(_G.Questie.icons) == "table" and _G.Questie.icons.glow or "Interface\\Buttons\\CheckButtonGlow")
			pin.glow:SetVertexColor(colour[1], colour[2], colour[3], alpha)
			Size(pin.glow, s * 1.13)
		end
		Look.Show(pin.glow, colour)
		local mark = at.icon.overlayTexture
		mark = mark and mark:IsShown() and mark:GetTexture()
		if mark then pin.mark:SetTexture(mark) end
		Look.Show(pin.mark, mark)
	end
	for i = #shown, n + 1, -1 do shown[i] = nil end
end
Window.OnDraw(Draw)

local since = EVERY
Window.OnTick(function(dt)
	since = since + dt
	if since < EVERY then return end
	since = 0
	Read()
	Draw()
end)
local function Again()
	since = EVERY
	Window.Redraw()
end
Window.OnClosed(Again)
ns.OnSetting("questie", Again)
ns.OnSetting("questiePlaces", Again)
ns.OnSetting("iconSize", Window.Redraw)

-- its icons larger and lit, or nil
function Questie.Point(quest)
	pointed = quest and quest > 0 and quest or nil
	if Window.IsOpen() then Draw() end
end

-- the map to a quest's icons: the whole of them, or those nearest the player if they're spread over the world
function Questie.GoTo(quest)
	if not quest or quest == 0 then return end
	Read()
	local px, py = ns.Units.PlayerPlace()
	local first, far
	for _, at in ipairs(list) do
		if at.quest == quest then
			local d = px and (at.x - px) ^ 2 + (at.y - py) ^ 2 or 0
			if not far or d < far then first, far = at, d end
		end
	end
	if not first then return end
	local x0, y0, x1, y1 = first.x, first.y, first.x, first.y
	for _, at in ipairs(list) do
		if at.quest == quest and math.abs(at.x - first.x) < 40 and math.abs(at.y - first.y) < 40 then
			x0, y0, x1, y1 = math.min(x0, at.x), math.min(y0, at.y), math.max(x1, at.x), math.max(y1, at.y)
		end
	end
	local view = Window.view
	local fit = math.min(view.w / (x1 - x0 + 25), view.h / (y1 - y0 + 25))
	Window.GlideTo((x0 + x1) / 2, (y0 + y1) / 2, math.min(fit, view:Whole() * 10))
end
