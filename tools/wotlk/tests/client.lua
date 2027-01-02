-- A small stand-in for the 3.3.5a client. A widget method that isn't here is an error, so the addon
-- can't lean on one by accident: add only methods the 3.3.5a client has.

T = { cursor = { 0, 0 }, down = false, missing = {}, chat = {}, frames = {}, errors = {}, time = 100,
	selects = 0, combat = false, instance = false, protected = false, bindings = { TOGGLEWORLDMAP = { "M" } },
	override = {}, addons = {}, popups = {}, facing = 0, tooltip = {}, locale = "enUS", screen = { 1600, 900 } }

--------------------------------------------------------------------------------
-- widgets
--------------------------------------------------------------------------------
local function Nothing() end
local Widget = {}
Widget.__index = function(_, k)
	local m = rawget(Widget, k)
	if m == nil and type(k) == "string" and k:match("^%u") then error("no such widget method: " .. k, 2) end
	return m
end
for name in ([[SetToplevel SetMovable SetResizable SetMinResize SetMaxResize SetUserPlaced
	SetClampedToScreen EnableMouse EnableMouseWheel RegisterForDrag StartMoving StartSizing StopMovingOrSizing
	SetAutoFocus SetPushedTexture SetDisabledCheckedTexture SetJustifyV RegisterForClicks SetHitRectInsets SetValueStep
	SetOrientation HighlightText SetNonSpaceWrap]]):gmatch("%S+") do
	Widget[name] = Nothing
end

local function New(kind, name, parent)
	local w = setmetatable({ kind = kind, parent = parent, scripts = {}, events = {}, points = {}, kids = {}, shown = true, w = 0, h = 0,
		scale = 1, alpha = 1, level = parent and (parent.level or 0) + 1 or 0, enabled = true }, Widget)
	if name then _G[name], w.name = w, name end
	T.frames[#T.frames + 1] = w
	w.serial = #T.frames
	if parent then parent.kids[#parent.kids + 1] = w end
	return w
end
-- the frame that shades quests' areas: a quest's area = { x, y, across, down }, a round one on its map,
-- or its poly = { { x, y }, ... }; asked in the map's parts
local function QuestPOIFrame(w)
	T.areas, w.drawn = w, {}
	for _, set in ipairs({ "SetFillTexture", "SetBorderTexture" }) do rawset(w, set, Nothing) end
	rawset(w, "DrawQuestBlob", function(_, id, on) w.drawn[id] = on or nil end)
	rawset(w, "UpdateMouseOverTooltip", function(_, x, y)
		T.asked = (T.asked or 0) + 1
		for i, q in ipairs(T.quests) do
			local a, p, odd = q.area, q.poly, false
			for i = 1, p and #p or 0 do
				local a, b = p[i], p[i % #p + 1]
				if (a[2] <= y) ~= (b[2] <= y) and x < a[1] + (b[1] - a[1]) * (y - a[2]) / (b[2] - a[2]) then odd = not odd end
			end
			if (a or p) and w.drawn[q.id] and T.SelectedFile() == q.place[2] and not (T.late and T.late > T.time)
				and (p and odd or a and ((x - a[1]) / a[3]) ^ 2 + ((y - a[2]) / a[4]) ^ 2 <= 1) then return i, 1 end
		end
	end)
end
function CreateFrame(kind, name, parent, template)
	assert(not template or template == "UIPanelCloseButton" or template == "UIPanelButtonTemplate" or template == "InputBoxTemplate", template)
	assert(template ~= "InputBoxTemplate" or name, "InputBoxTemplate needs a name")
	local w = New(kind, name, parent)
	w.template = template
	if kind == "QuestPOIFrame" then QuestPOIFrame(w) end
	if template == "UIPanelCloseButton" then w.w, w.h = 32, 32 end
	if template == "InputBoxTemplate" then for _, part in ipairs({ "Left", "Middle", "Right" }) do New("Texture", name .. part, w) end end
	return w
end
function Widget:CreateTexture(_, layer) local t = New("Texture", nil, self); t.layer = layer; return t end
-- the game's own fonts: their size and colour
local FONTS = { GameFontNormal = { 12, 1, 0.82, 0 }, GameFontNormalSmall = { 10, 1, 0.82, 0 }, GameFontHighlight = { 12, 1, 1, 1 },
	GameFontHighlightSmall = { 10, 1, 1, 1 }, GameFontDisable = { 12, 0.5, 0.5, 0.5 }, GameFontDisableSmall = { 10, 0.5, 0.5, 0.5 },
	GameFontNormalLarge = { 16, 1, 0.82, 0 }, NumberFontNormalSmall = { 12, 1, 1, 1, nil, "OUTLINE" },
	QuestTitleFont = { 18, 0, 0, 0, "Fonts\\MORPHEUS.TTF" }, QuestFont = { 13, 0, 0, 0 }, QuestFontNormalSmall = { 12, 0, 0, 0 } }
function Widget:SetFontObject(font)
	local f = assert(FONTS[font], font)
	self.font, self.ink = { f[5] or "Fonts\\FRIZQT__.TTF", f[1], f[6] }, { f[2], f[3], f[4], 1 }
	self.shade = { 0, 0, 0, font:find("^Quest") and 0 or 1 }         -- (the quests' are plain ink)
end
function Widget:CreateFontString(_, layer, font)
	local fs = New("FontString", nil, self)
	local f = font and assert(FONTS[font], font) or { 12, 1, 1, 1 }
	fs.layer, fs.font, fs.ink = layer, { f[5] or "Fonts\\FRIZQT__.TTF", f[1], f[6] }, { f[2], f[3], f[4], 1 }
	fs.shade = { 0, 0, 0, font and font:find("^Quest") and 0 or 1 }
	return fs
end
function Widget:SetJustifyH(v) self.justify = v end
function Widget:SetThumbTexture(file) self.thumb, self.knob = file, New("Texture", nil, self) end
function Widget:GetThumbTexture() return self.knob end
function Widget:SetMinMaxValues(lo, hi) self.lo, self.hi = lo, hi end
function Widget:SetValue(v)
	v = math.max(self.lo or v, math.min(self.hi or v, v))
	local was = self.value
	self.value = v
	if v ~= was and self.scripts.OnValueChanged then self.scripts.OnValueChanged(self, v) end
end
function Widget:GetValue() return self.value or 0 end
function Widget:SetVerticalScroll(v) self.scroll = v end
function Widget:GetVerticalScroll() return self.scroll or 0 end
function Widget:SetScrollChild(c) self.child, c.scrolled = c, self end
-- (its pictures: only whether they show matters here)
for _, get in ipairs({ "GetNormalTexture", "GetPushedTexture", "GetDisabledTexture", "GetHighlightTexture" }) do
	Widget[get] = function(self)
		self.faces = self.faces or {}
		self.faces[get] = self.faces[get] or New("Texture", nil, self)
		return self.faces[get]
	end
end
function Widget:SetNormalTexture(file) self.normal = file end
function Widget:SetHighlightTexture(file) self.highlight = file end
function Widget:SetCheckedTexture(file) self.tick = file end
function Widget:SetBackdropColor(...) self.fill = { ... } end
function Widget:SetBackdropBorderColor(...) self.edge = { ... } end
function Widget:SetFrameStrata(v) self.strata = v end
function Widget:SetBlendMode(v) self.blend = v end
function Widget:SetGradientAlpha(way, ...) self.gradient = { way, ... } end
function Widget:GetScript(name) return self.scripts[name] end
function Widget:GetTexture() return self.file end
function Widget:GetName() return self.name end
function Widget:Click(button)
	if self.kind == "CheckButton" then self.checked = not self.checked end
	if self.enabled and self.scripts.OnClick then self.scripts.OnClick(self, button or "LeftButton") end
end
function Widget:GetStringHeight()
	local size = self.font[2]
	local lines = T.lines and T.lines(self) or self.w > 0 and math.max(1, math.ceil(self:GetStringWidth() / self.w)) or 1
	return lines * size * 1.15
end
function Widget:SetScript(event, fn) self.scripts[event] = fn end
function Widget:HookScript(event, fn)
	local old = self.scripts[event]
	self.scripts[event] = function(...) if old then old(...) end fn(...) end
end
function Widget:RegisterEvent(event) self.events[event] = true end
function Widget:UnregisterEvent(event) self.events[event] = nil end
local function Resized(self) if self.scripts.OnSizeChanged then self.scripts.OnSizeChanged(self, self.w, self.h) end end
function Widget:SetWidth(v) self.w = v; Resized(self) end
function Widget:SetHeight(v) self.h = v; Resized(self) end
function Widget:GetWidth() return self.w end
function Widget:GetHeight() return self.h end
function Widget:SetScale(v) self.scale = v end
function Widget:GetScale() return self.scale end
function Widget:GetEffectiveScale() return self.scale * (self.parent and self.parent:GetEffectiveScale() or 1) end
function Widget:SetParent(p) self.parent = p end
function Widget:GetFrameStrata() return self.strata or self.parent and self.parent:GetFrameStrata() or "MEDIUM" end
function Widget:GetParent() return self.parent end
function Widget:SetDrawLayer(layer) self.layer = layer end
-- (what's in a frame goes up and down with it)
function Widget:SetFrameLevel(v)
	assert(v >= 0)
	for _, kid in ipairs(self.kids) do kid:SetFrameLevel(math.max(0, kid.level + v - self.level)) end
	self.level = v
end
function Widget:GetFrameLevel() return self.level end
function Widget:SetAllPoints(over) self.points = { { "ALL" } }; self.over = over end
function Widget:ClearAllPoints() self.points = {} end
-- (a point that's set again takes the place of the one it had, as in the client)
function Widget:SetPoint(...)
	T.points = (T.points or 0) + 1
	local at = #self.points + 1
	for i, p in ipairs(self.points) do if p[1] == (...) then at = i end end
	self.point = { ... }
	self.points[at] = self.point
end
-- the window's place, from its TOPLEFT or CENTER; everything else at the screen's corner
function Widget:GetLeft()
	if self ~= OpenMapFrame then return 0 end
	return self.point[1] == "TOPLEFT" and self.point[4] or (T.screen[1] / self.scale - self.w) / 2
end
function Widget:GetTop()
	if self ~= OpenMapFrame then return T.screen[2] end
	local top = T.screen[2] / self.scale
	return self.point[1] == "TOPLEFT" and top + self.point[5] or (top + self.h) / 2
end
function Widget:SetAlpha(v) self.alpha = v end
function Widget:SetVertexColor(r, g, b, a) T.colours = (T.colours or 0) + 1; self.colour = { r, g, b }; self.alpha = a or 1 end
function Widget:SetDesaturated(v) self.grey = v and true or false; return 1 end
function Widget:SetFont(file, size, flags) self.font = { file, size, flags }; return 1 end
function Widget:GetFont() return unpack(self.font) end
function Widget:SetTextColor(r, g, b, a) self.ink = { r, g, b, a or 1 } end
function Widget:SetShadowColor(r, g, b, a) self.shade = { r, g, b, a or 1 } end
function Widget:SetShadowOffset(x, y) self.shadeAt = { x, y } end
-- (T.measure: the game's own font, where it's at hand)
function Widget:GetStringWidth()
	if T.measure then return T.measure(self:GetText(), self.font[2]) end
	return 0.6 * (self.font and self.font[2] or 12) * select(2, self:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("[^\128-\191]", ""))
end
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"
-- (the real client repeats a backdrop's picture across only: down, its last row is smeared. The addon's own never use it)
function Widget:SetBackdrop(b) self.fill, self.edge = nil, nil; self.backdrop = b and { bgFile = b.bgFile, tileSize = b.tileSize, edgeFile = b.edgeFile, edgeSize = b.edgeSize } end
function Widget:SetText(text)
	self.text_ = text
	if self.kind == "EditBox" and self.scripts.OnTextChanged then self.scripts.OnTextChanged(self) end
end
function Widget:GetText() return self.text_ or "" end
-- (about what the game's small font takes, accents counted once)
function Widget:GetTextWidth()
	if T.measure then return T.measure(self:GetText(), 12) end
	return 6.2 * select(2, self:GetText():gsub("[^\128-\191]", ""))
end
function Widget:SetFocus() self.focus = true; if self.scripts.OnEditFocusGained then self.scripts.OnEditFocusGained(self) end end
function Widget:ClearFocus()
	local had = self.focus
	self.focus = false
	if had and self.scripts.OnEditFocusLost then self.scripts.OnEditFocusLost(self) end
end
function Widget:HasFocus() return self.focus end
function Widget:SetChecked(v) self.checked = v and true or false end
function Widget:GetChecked() return self.checked end
function Widget:Enable() self.enabled = true end
function Widget:Disable() self.enabled = false end
function Widget:IsProtected() return T.protected end
function Widget:IsShown() return self.shown end
function Widget:Show()
	local was = self.shown
	self.shown = true
	if not was and self.scripts.OnShow then self.scripts.OnShow(self) end
end
function Widget:Hide()
	local was = self.shown
	self.shown = false
	if was and self.scripts.OnHide then self.scripts.OnHide(self) end
end
function Widget:SetTexture(file, ...)
	self.file = file
	if type(file) == "string" and T.missing[file:match("[^\\]+$")] then return nil end
	return 1
end
function Widget:SetTexCoord(...) self.coord = { ... } end
function Widget:GetTexCoord() return unpack(self.coord or { 0, 0, 0, 1, 1, 0, 1, 1 }) end
function Widget:SetOwner() T.tooltip = {} end
function Widget:SetHyperlink(link) T.tooltip[#T.tooltip + 1] = link end
function Widget:AddLine(text) T.tooltip[#T.tooltip + 1] = text end

UIParent = New("Frame")
UIParent.w, UIParent.h = T.screen[1], T.screen[2]
WorldMapFrame = New("Frame")
WorldMapFrame.shown = false
Minimap = New("Minimap")
Minimap.w, Minimap.h = 140, 140
function Widget:GetCenter() return T.screen[1] - 100, T.screen[2] - 100 end
InterfaceOptionsFrame, GameMenuFrame = New("Frame"), New("Frame")
InterfaceOptionsFrame.shown, GameMenuFrame.shown = false, false
T.categories = {}
function InterfaceOptions_AddCategory(f) T.categories[#T.categories + 1] = f end
function HideUIPanel(f) f:Hide() end
WorldMapDetailFrame = New("Frame", nil, WorldMapFrame)
WorldMapDetailFrame.w, WorldMapDetailFrame.h = 1002, 668
GameTooltip = New("GameTooltip")
GameTooltip.shown = false
UISpecialFrames, SlashCmdList, StaticPopupDialogs = {}, {}, {}
RAID_CLASS_COLORS = { MAGE = { r = 0.41, g = 0.8, b = 0.94 }, WARRIOR = { r = 0.78, g = 0.61, b = 0.43 } }
tinsert = table.insert
DEFAULT_CHAT_FRAME = { AddMessage = function(_, text) T.chat[#T.chat + 1] = text end,
	HookScript = function(_, name, fn) T.chatClick = name == "OnHyperlinkClick" and fn end }
function GetCursorPosition() return T.cursor[1], T.cursor[2] end
function IsMouseButtonDown() return T.down end
function IsShiftKeyDown() return T.shift end
function IsModifiedClick() return T.shift and 1 or nil end
function HandleModifiedItemClick(link) T.linked = link end
MAX_QUESTLOG_QUESTS = 25
ERR_ZONE_EXPLORED, ERR_ZONE_EXPLORED_XP = "Discovered: %s", "Discovered %s: %d experience gained"
OKAY = "Okay"
function PlaySound(name) T.sound = name end
WORLD_MAP, PLAYER, QUEST_LOG, COMPLETE = "World Map", "Player", "Quest Log", "Complete"
function ShowUIPanel(f) f:Show() end
function GetUnitSpeed(unit) return unit == "player" and T.speed or 0 end
function UnitOnTaxi() return T.taxi end
function MouseIsOver() return T.over end
function UnitLevel() return T.level or 12 end
function GetQuestDifficultyColor(level)
	local d = level - (T.level or 12)
	if d >= 5 then return { r = 1, g = 0.1, b = 0.1 } elseif d >= -2 then return { r = 1, g = 1, b = 0 } end
	return { r = 0.25, g = 0.75, b = 0.25 }
end
-- the quest log: { title, level = } or { title, header = true, collapsed = }
T.quests, T.watched = {}, {}
local function Log()
	local out, hidden = {}, false
	for _, q in ipairs(T.quests) do
		if q.header then hidden = q.collapsed end
		if q.header or not hidden then out[#out + 1] = q end
	end
	return out
end
function GetNumQuestLogEntries()
	local n = 0
	for _, q in ipairs(T.quests) do if not q.header then n = n + 1 end end
	return #Log(), n
end
function GetQuestLogTitle(i)
	local q = Log()[i]
	if not q then return nil end
	return q[1], q.level or 0, q.tag, 0, q.header and 1 or nil, q.collapsed and 1 or nil, q.complete, nil, q.id
end
function GetNumQuestLeaderBoards(i) return #(Log()[i].goals or {}) end
-- the places the client has of them: a quest's place = { map's number, its file, x, y }
function GetQuestWorldMapAreaID(id)
	for _, q in ipairs(T.quests) do if q.id == id and q.place then return q.place[1], 0 end end
	return 0, 0
end
function SetMapByID(id)
	for _, q in ipairs(T.quests) do
		for c, continent in ipairs(T.world) do
			for z, zone in ipairs(continent) do if q.place and q.place[1] == id and zone[1] == q.place[2] then return SetMapZoom(c, z) end end
		end
	end
end
local visible = {}
-- (the client has none while its own option for them is off)
T.cvars = { questPOI = "1" }
function GetCVar(name) return T.cvars[name] end
function SetCVar(name, value) T.cvars[name] = tostring(value) end
function QuestMapUpdateAllQuests()
	visible = {}
	if T.cvars.questPOI == "0" then return 0 end
	for _, q in ipairs(T.quests) do if q.place and q.place[2] == T.SelectedFile() then visible[#visible + 1] = q end end
	return #visible
end
function QuestPOIUpdateIcons() end
function QuestPOIGetQuestIDByVisibleIndex(i) return visible[i] and visible[i].id, i end
function QuestPOIGetIconInfo(id)
	for _, q in ipairs(visible) do if q.id == id then return q.complete == 1, q.place[3], q.place[4], 1 end end
end
function GetQuestLogLeaderBoard(j, i) local g = Log()[i].goals[j]; return g[1], "monster", g[2] end
function ExpandQuestHeader(i) Log()[i].collapsed = nil; T.Fire("QUEST_LOG_UPDATE") end
function CollapseQuestHeader(i) Log()[i].collapsed = true; T.Fire("QUEST_LOG_UPDATE") end
-- its text and rewards are the selected entry's: { story =, asked =, money =, xp =, choices = { { name, icon, many, quality } }, given = }
T.entry = 0
function GetQuestLogSelection() return T.entry end
function SelectQuestLogEntry(i) T.entry = i end
T.shared, T.abandoning = {}, nil
function GetQuestLogPushable() return Log()[T.entry] and Log()[T.entry].pushable and 1 or nil end
function QuestLogPushQuest() T.shared[#T.shared + 1] = Log()[T.entry].id end
function SetAbandonQuest() T.abandoning = Log()[T.entry] end
function GetAbandonQuestName() return T.abandoning and T.abandoning[1] end
function GetAbandonQuestItems() return T.abandoning and T.abandoning.items end
local function Picked() return Log()[T.entry] or {} end
function GetQuestLogQuestText() return Picked().story, Picked().asked end
function GetQuestLogRewardMoney() return Picked().money or 0 end
function GetQuestLogRewardXP() return Picked().xp or 0 end
function GetNumQuestLogChoices() return #(Picked().choices or {}) end
function GetNumQuestLogRewards() return #(Picked().given or {}) end
function GetQuestLogChoiceInfo(i) return unpack(Picked().choices[i]) end
function GetQuestLogRewardInfo(i) return unpack(Picked().given[i]) end
function GetQuestLogItemLink(kind, i) return kind .. ":" .. i end
function GetCoinTextureString(v) return ("%dg %ds %dc"):format(v / 10000, v / 100 % 100, v % 100) end
BACK, FAILED, TRACK_QUEST_ABBREV, QUEST_DESCRIPTION, QUEST_REWARDS, LEVEL, DAILY = "Back", "Failed", "Track", "Description", "Rewards", "Level", "Daily"
ABANDON_QUEST_ABBREV, SHARE_QUEST_ABBREV = "Abandon", "Share"
REWARD_CHOICES, REWARD_ITEMS = "You will be able to choose one of these rewards:", "You will also receive:"
REWARD_ITEMS_ONLY, EXPERIENCE_COLON = "You will receive:", "Experience:"
function IsQuestWatched(i) return T.watched[Log()[i].id] end
function AddQuestWatch(i) T.watched[Log()[i].id] = 1 end
function RemoveQuestWatch(i) T.watched[Log()[i].id] = nil end
function GetFramerate() return 60 end
function GetTime() return T.time end
function GetLocale() return T.locale end
function geterrorhandler() return function(err) T.errors[#T.errors + 1] = err end end

--------------------------------------------------------------------------------
-- the world: each continent's zones in the client's order, by file and by name
--------------------------------------------------------------------------------
T.world = {
	{ file = "Kalimdor", { "AzuremystIsle", "Azuremyst Isle" }, { "Barrens", "The Barrens" }, { "Durotar", "Durotar" }, { "Ogrimmar", "Orgrimmar" } },
	{ file = "Azeroth", { "Elwynn", "Elwynn Forest" }, { "EversongWoods", "Eversong Woods" }, { "SilvermoonCity", "Silvermoon City" },
		{ "Stormwind", "Stormwind City" }, { "Westfall", "Westfall" } },
	{ file = "Expansion01", { "Hellfire", "Hellfire Peninsula" } },
	{ file = "Northrend", { "Dragonblight", "Dragonblight" } },
}
T.explored = {}              -- file -> { { w, h, x, y }, ... }
T.sel = { c = 2, z = 1 }     -- the selected map; { file = } alone for an instance's
T.where = { c = 2, z = 1 }   -- ... and the one the player is on
-- where units are: file, x, y, and the continent (c) with the place on its map (cx, cy)
T.units = { player = { name = "Me", class = "MAGE", file = "Elwynn", x = 0.5, y = 0.5, c = 2, cx = 0.45, cy = 0.67 } }

local function File(sel)
	if sel.file then return sel.file end
	local c = T.world[sel.c]
	return c and (sel.z == 0 and c.file or c[sel.z][1])
end
function T.SelectedFile() return File(T.sel) end
function GetMapInfo() return File(T.sel) end
function GetCurrentMapContinent() return T.sel.c or -1 end
function GetCurrentMapZone() return T.sel.z or 0 end
function GetCurrentMapDungeonLevel() return T.sel.file and T.sel.floor or 0 end
function DungeonUsesTerrainMap() return T.terrain end
function SetDungeonMapLevel(n) T.sel.floor = n end
function GetPlayerFacing() return T.facing end
function IsIndoors() return T.indoors and 1 or nil end
function GetMapContinents()
	if T.locale == "esES" then return "Kalimdor", "Reinos del Este", "Terrallende", "Rasganorte" end
	return "Kalimdor", "Eastern Kingdoms", "Outland", "Northrend"
end
function GetMapZones(c)
	local out = {}
	for i, z in ipairs(T.world[c]) do out[i] = z[2] end
	return unpack(out)
end
local function Select(sel)
	T.selects = T.selects + 1
	if WorldMapFrame.shown then T.touched = true end
	T.sel = sel
	T.overlays = {}
	for i, o in ipairs(T.explored[File(sel)] or {}) do T.overlays[i] = o end
	T.Fire("WORLD_MAP_UPDATE")
end
function SetMapToCurrentZone() Select({ c = T.where.c, z = T.where.z, file = T.where.file, floor = T.where.floor }) end
function SetMapZoom(c, z)
	assert(z ~= 0, "SetMapZoom(c, 0)")
	Select({ c = c, z = z or 0 })
end
function GetPlayerMapPosition(unit)
	local u = T.units[unit]
	if u and u.file == File(T.sel) and (u.floor or 0) == (T.sel.floor or 0) then return u.x, u.y end
	if u and T.sel.c == u.c and T.sel.z == 0 then return u.cx, u.cy end
	return 0, 0
end
function UnitIsGhost(u) return T.corpse and u == "player" and 1 or nil end
function GetCorpseMapPosition()
	local at = T.corpse
	if at and at.file == File(T.sel) then return at.x, at.y end
	if at and T.sel.c == at.c and T.sel.z == 0 then return at.cx, at.cy end
	return 0, 0
end
CORPSE_RED = "|cffff2020Corpse|r"
-- the marks on a zone's map: { its file, name, what's said of it, its mark, x, y }
T.landmarks = {}
local function Landmarks()
	local out = {}
	for _, m in ipairs(T.landmarks) do if m[1] == File(T.sel) then out[#out + 1] = m end end
	return out
end
function GetNumMapLandmarks() return #Landmarks() end
function GetMapLandmarkInfo(i) return unpack(Landmarks()[i], 2) end
T.overlays = {}
function GetNumMapOverlays() return #T.overlays end
function GetMapOverlayInfo(i)
	local o = T.overlays[i]
	return "Interface\\WorldMap\\x", o[1], o[2], o[3], o[4]
end
function IsInInstance() if T.instance then return 1, T.instance == true and "party" or T.instance end return nil, "none" end
function GetInstanceInfo() return T.inside or "Azeroth", T.instance and "party" or "none" end
-- (the dungeon finder's names, by its numbers)
T.finder = {}
function GetLFGDungeonInfo(id) return T.finder[id] end
function UnitFactionGroup() return T.faction or "Alliance", T.faction or "Alliance" end
bit = bit or { band = function(a, b)
	local r, p = 0, 1
	while a > 0 and b > 0 do
		if a % 2 == 1 and b % 2 == 1 then r = r + p end
		a, b, p = math.floor(a / 2), math.floor(b / 2), p * 2
	end
	return r
end }

local function Count(kind) local n = 0; while T.units[kind .. (n + 1)] do n = n + 1 end return n end
function GetNumRaidMembers() return Count("raid") end
function GetNumPartyMembers() return Count("party") end
function UnitExists(u) return T.units[u] ~= nil end
function UnitIsConnected(u) return not T.units[u].offline end
function UnitIsUnit(a, b) return T.units[a].name == T.units[b].name end
function UnitName(u) return T.units[u].name end
function UnitClass(u) return "Class", T.units[u].class end

--------------------------------------------------------------------------------
-- keys, addons, popups
--------------------------------------------------------------------------------
function InCombatLockdown() return T.combat end
function GetBindingKey(action) return unpack(T.bindings[action] or {}) end
local function Bindings(fn) assert(not T.combat, "a protected call in combat"); fn(); T.Fire("UPDATE_BINDINGS") end
function SetOverrideBinding(_, _, key, action) Bindings(function() T.override[key] = action end) end
function ClearOverrideBindings() Bindings(function() T.override = {} end) end
function ToggleFrame(frame)
	assert(not (T.combat and T.protected), "a protected call in combat")
	if frame:IsShown() then return frame:Hide() end
	-- (the client's ShowUIPanel closes the windows Escape would, first)
	for _, name in ipairs(UISpecialFrames) do if _G[name]:IsShown() then _G[name]:Hide() end end
	frame:Show()
end
-- a key pressed: with Blizzard's map at its full size that map gets it (WorldMapFrame_OnKeyDown), else its action runs.
-- (GetBindingFromClick finds override bindings first)
T.full = true
local function Resolve(key)
	if T.override[key] then return T.override[key] end
	for action, keys in pairs(T.bindings) do
		for _, k in ipairs(keys) do if k == key then return action end end
	end
end
function GetBindingFromClick(key) return Resolve(key) end
WorldMapFrame.scripts.OnKeyDown = function(_, key)
	if GetBindingFromClick(key) == "TOGGLEWORLDMAP" then ToggleFrame(WorldMapFrame) end
end
function T.Press(key)
	if WorldMapFrame.shown and T.full then return WorldMapFrame.scripts.OnKeyDown(WorldMapFrame, key) end
	local action = Resolve(key)
	if action == "OPENMAP_TOGGLE" then OpenMap_Toggle() elseif action == "TOGGLEWORLDMAP" then ToggleFrame(WorldMapFrame) end
end
-- what the mouse is on: the map, or T.focus
function GetMouseFocus() return T.focus or OpenMap_Area and OpenMap_Area() end
function GetNumAddOns() return #T.addons end
local function AddOn(which)
	if type(which) == "number" then return T.addons[which] end
	for _, a in ipairs(T.addons) do if a.name == which then return a end end
end
-- (one asked for by name that isn't there still has its name)
function GetAddOnInfo(which)
	local a = AddOn(which)
	if not a then return which, nil, nil, nil, nil, "MISSING" end
	return a.name, a.title, nil, 1, 1
end
function IsAddOnLoaded(which) local a = AddOn(which); return a and not a.asleep and 1 or nil end
-- { asleep = true, Load = fn() }: one that loads on demand
function LoadAddOn(which)
	local a = AddOn(which)
	if not a then return nil, "MISSING" end
	if a.asleep then
		a.asleep = nil
		a.Load()
		T.Fire("ADDON_LOADED", a.name)
	end
	return 1
end
function GetAddOnMetadata(which, field)
	if which == "OpenMap" then return field == "Version" and (T.version or "test") or field == "X-Released" and T.released or nil end
	local a = AddOn(which)
	return a and (field == "Title" and a.title or field == "X-Category" and a.category) or nil
end
function UpdateAddOnMemoryUsage() end
function GetAddOnMemoryUsage() return 2048 end
function StaticPopup_Hide() end
T.now, T.sent = 1e9, {}
function time() return T.now + math.floor(T.time) end
function IsInGuild() return T.guild end
function SendAddonMessage(prefix, text, channel) T.sent[#T.sent + 1] = channel .. " " .. prefix .. " " .. text end
function StaticPopup_Show(which, text) T.popups[#T.popups + 1] = { which, text } end

--------------------------------------------------------------------------------
-- the test's own
--------------------------------------------------------------------------------
function T.Fire(event, ...)
	for _, f in ipairs(T.frames) do
		if f.events[event] and f.scripts.OnEvent then f.scripts.OnEvent(f, event, ...) end
	end
end
-- every frame's OnUpdate that would run, once
function T.Tick(dt)
	dt = dt or 1 / 60
	T.time = T.time + dt
	for _, f in ipairs(T.frames) do
		if f.scripts.OnUpdate then
			local up, on = f, true
			while up do on, up = on and up.shown, up.parent end
			if on then f.scripts.OnUpdate(f, dt) end
		end
	end
end
