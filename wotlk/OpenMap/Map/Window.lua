-- The window: its frame and buttons, the wheel to zoom and dragging to move the map.

local _, ns = ...
local L = ns.L

local Window = {}
ns.Window = Window

local WIDTH, HEIGHT = 1200, 700
local MIN_WIDTH, MIN_HEIGHT = 700, 400
local SIDE, TOP, STRIP, BOTTOM = 8, 24, 30, 8   -- px round the map: the border, its title bar, and the path under it
local QUESTS, LEAST = 330, 560               -- the quest log's width, and the least the map keeps beside it
Window.SIDE, Window.TOP, Window.BOTTOM, Window.QUESTS = SIDE, TOP, BOTTOM, QUESTS
local WHEEL = 1.25
local OPEN_SCALE = 12
local CLOSEST, CLOSEST_PAINTED = 60, 32      -- the closest scale with the terrain, and without
local STILL = 4                              -- px the mouse may move in a click

local dirty, placed, full = false, false, false
local drags                                  -- the cursor's last place while the map is dragged
local pressed, dragged                       -- where the mouse went down, and whether it's moved since
local drawn, ticks, closed, opened, changed, going = {}, {}, {}, {}, {}, {}

local frame = CreateFrame("Frame", "OpenMapFrame", UIParent)
frame:Hide()
frame:SetWidth(WIDTH)
frame:SetHeight(HEIGHT)
frame:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
frame:SetFrameStrata("HIGH")
frame:SetToplevel(true)
frame:SetMovable(true)
frame:SetResizable(true)
frame:SetMinResize(MIN_WIDTH, MIN_HEIGHT)
frame:SetClampedToScreen(true)
frame:EnableMouse(true)
tinsert(UISpecialFrames, "OpenMapFrame")     -- Escape closes it

-- a scroll frame is what clips on this client: the map hangs from its child
local area = CreateFrame("ScrollFrame", nil, frame)
area:SetPoint("TOPLEFT", frame, "TOPLEFT", SIDE, -TOP - STRIP)
area:EnableMouse(true)
area:EnableMouseWheel(true)
local canvas = CreateFrame("Frame", nil, area)
area:SetScrollChild(canvas)

local view = ns.View.New(WIDTH, HEIGHT, { 0, 0, ns.Geometry.WIDTH, ns.Geometry.HEIGHT })
Window.view, Window.canvas, Window.area, Window.frame = view, canvas, area, frame
ns.Layers.Create(canvas)

local Look = ns.Look
local ground = Look.Ground(frame, TOP)
-- what's behind the map, or only under the path
function Window.Ground(whole) ground(whole, TOP + STRIP) end
local border = Look.Metal(frame)
border:SetFrameLevel(ns.Layers.top + 24)
Window.border = border

local bar = CreateFrame("Frame", nil, frame)
bar:SetPoint("TOPLEFT", frame, "TOPLEFT", SIDE, -4)
bar:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -SIDE, -4)
bar:SetHeight(20)
bar:SetFrameLevel(ns.Layers.top + 25)
bar:EnableMouse(true)
bar:RegisterForDrag("LeftButton")

local title = Look.Text(bar, "GameFontNormal", WORLD_MAP)
title:SetPoint("CENTER", bar, "CENTER", 0, -1)
Look.Dress(function(dark) title:SetTextColor(unpack(dark and { 0.95, 0.95, 0.95 } or { 1, 0.82, 0 })) end)

-- the game's map in the corner, where its windows have their portrait
local face = bar:CreateTexture(nil, "ARTWORK")
face:SetTexture("Interface\\WorldMap\\UI-World-Icon")
Look.Size(face, 40)
face:SetPoint("TOPLEFT", frame, "TOPLEFT", 5, -5)
local ring = bar:CreateTexture(nil, "OVERLAY")
ring:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
Look.Size(ring, 104)
ring:SetPoint("TOPLEFT", face, "TOPLEFT", -12, 12)
Look.Dress(function(dark)
	Look.Show(face, not dark)
	Look.Show(ring, not dark)
end)

local close = CreateFrame("Button", nil, bar, "UIPanelCloseButton")
close:SetPoint("TOPRIGHT", frame, "TOPRIGHT", 2, 1)
close:SetScript("OnClick", function() frame:Hide() end)
Look.Close(close)

-- a plain button as wide as its text
function Window.Button(parent, text, onClick)
	local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
	b:SetHeight(20)
	b:SetScript("OnClick", onClick)
	b:SetText(text)
	b:SetWidth(b:GetTextWidth() + 24)
	Look.Button(b)
	return b
end

-- the list under one of those buttons, which its next click takes away, as does one anywhere on the map
local drop
function Window.Drop(button, items, most)
	if not drop then
		drop = Look.Menu(frame)
		Window.drop = drop
	end
	-- (by where the window is now: the client raises it, and all that's in it, as it's clicked)
	local level = border:GetFrameLevel() - 2
	if drop:GetFrameLevel() ~= level then drop:SetFrameLevel(level) end
	if drop:IsShown() and drop.of == button and not items.again then return drop:Hide() end
	drop.of = button
	local w = drop:Fill(items, most)
	drop:ClearAllPoints()
	-- (kept in the window)
	drop:SetPoint("TOPLEFT", button, "BOTTOMLEFT", math.min(0, frame:GetLeft() + frame:GetWidth() - SIDE - w - button:GetLeft()), -2)
	drop:Show()
end
function Window.CloseDrop() if drop then drop:Hide() end end

local fullButton = CreateFrame("Button", nil, bar)
Look.Size(fullButton, 32)
fullButton:SetPoint("RIGHT", close, "LEFT", 9, 0)
fullButton:SetHighlightTexture("Interface\\Buttons\\UI-Panel-MinimizeButton-Highlight", "ADD")
fullButton:SetScript("OnClick", function() Window.SetFull(not full) end)
fullButton:SetScript("OnEnter", function() Look.Tip(fullButton, "ANCHOR_LEFT", full and L["Window"] or L["Full screen"]) end)
fullButton:SetScript("OnLeave", Look.NoTip)
local square = CreateFrame("Frame", nil, fullButton)      -- (the dark style's: a small window's outline)
square:SetPoint("CENTER", fullButton, "CENTER", 0, 0)
square:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
square:SetBackdropBorderColor(1, 1, 1, 0.9)
local function DressFull(dark)
	Look.Faces(fullButton, not dark)
	Look.Show(square, dark)
	Look.Size(square, full and 8 or 10)
end

-- the path to what's in view, and the search
local strip = CreateFrame("Frame", nil, frame)
strip:SetPoint("TOPLEFT", frame, "TOPLEFT", SIDE, -TOP)
strip:SetHeight(STRIP)
strip:SetFrameLevel(ns.Layers.top + 10)
Window.bar, Window.strip = bar, strip
local line = strip:CreateTexture(nil, "ARTWORK")
line:SetTexture("Interface\\Buttons\\WHITE8X8")
line:SetVertexColor(0, 0, 0, 0.8)
line:SetHeight(2)
line:SetPoint("BOTTOMLEFT", strip, "BOTTOMLEFT", 0, 0)
line:SetPoint("BOTTOMRIGHT", strip, "BOTTOMRIGHT", 0, 0)

-- the map's edges sink into the shade, as under the game's own map's frame
local shade = CreateFrame("Frame", nil, area)
shade:SetAllPoints(area)
shade:SetFrameLevel(ns.Layers.top + 7)
for _, s in ipairs({ { "TOPLEFT", "TOPRIGHT", "VERTICAL", 0, 0.45 }, { "BOTTOMLEFT", "BOTTOMRIGHT", "VERTICAL", 0.45, 0 },
	{ "TOPLEFT", "BOTTOMLEFT", "HORIZONTAL", 0.45, 0 }, { "TOPRIGHT", "BOTTOMRIGHT", "HORIZONTAL", 0, 0.45 } }) do
	local tex = shade:CreateTexture(nil, "ARTWORK")
	tex:SetTexture("Interface\\Buttons\\WHITE8X8")
	tex:SetPoint(s[1], shade, s[1], 0, 0)
	tex:SetPoint(s[2], shade, s[2], 0, 0)
	if s[3] == "VERTICAL" then tex:SetHeight(14) else tex:SetWidth(14) end
	tex:SetGradientAlpha(s[3], 0, 0, 0, s[4], 0, 0, 0, s[5])
end

local grip = CreateFrame("Button", nil, frame)
grip:SetWidth(16)
grip:SetHeight(16)
grip:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -5, 5)
grip:SetFrameLevel(ns.Layers.top + 26)
grip:SetNormalTexture("Interface\\ChatFrame\\UI-ChatIM-SizeGrabber-Up")

--------------------------------------------------------------------------------
-- its place and size, kept for each character
--------------------------------------------------------------------------------
local function Fit()
	local w, h = frame:GetWidth() - 2 * SIDE, frame:GetHeight() - TOP - STRIP - BOTTOM
	local beside = ns.Get("questLog") and w - QUESTS >= LEAST
	if beside then w = w - QUESTS end
	strip:SetWidth(w)
	area:SetWidth(w)
	area:SetHeight(h)
	canvas:SetWidth(w)
	canvas:SetHeight(h)
	view:Resize(w, h)
	dirty = true
	if ns.Quests then Look.Show(ns.Quests.panel, beside) end
	for _, fn in ipairs(changed) do fn() end
end

local function Apply()
	local scale = ns.Get("scale")
	frame:SetScale(scale)
	local w, h = UIParent:GetWidth() / scale, UIParent:GetHeight() / scale
	frame:ClearAllPoints()
	if full then
		frame:SetWidth(w)
		frame:SetHeight(h)
		frame:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 0, 0)
		grip:Hide()
	else
		local p = type(ns.char.window) == "table" and ns.char.window or {}
		local fw = math.min(w, ns.IsNumber(p.w, MIN_WIDTH, 1e4) and p.w or WIDTH)
		local fh = math.min(h, ns.IsNumber(p.h, MIN_HEIGHT, 1e4) and p.h or HEIGHT)
		frame:SetWidth(fw)
		frame:SetHeight(fh)
		-- (kept on the screen, whatever its size was then)
		local x = math.max(0, math.min(w - fw, ns.IsNumber(p.x, -1e4, 1e4) and p.x or (w - fw) / 2))
		local y = math.max(0, math.min(h - fh, ns.IsNumber(p.y, -1e4, 1e4) and p.y or (h - fh) / 2))
		frame:SetPoint("TOPLEFT", UIParent, "TOPLEFT", x, -y)
		grip:Show()
	end
	local picture = "Interface\\Buttons\\UI-Panel-" .. (full and "Smaller" or "Bigger") .. "Button-"
	fullButton:SetNormalTexture(picture .. "Up")
	fullButton:SetPushedTexture(picture .. "Down")
	DressFull(Look.IsDark())
	Fit()
	placed = true
end

Look.Dress(function(dark) if placed then DressFull(dark) end end)

local function Keep()
	frame:StopMovingOrSizing()
	frame:SetUserPlaced(false)               -- (the client would keep its own idea of its place)
	if full or not placed or not frame:GetLeft() then return end
	ns.char.window = { x = frame:GetLeft(), y = UIParent:GetHeight() / frame:GetScale() - frame:GetTop(),
		w = frame:GetWidth(), h = frame:GetHeight() }
end

function Window.SetFull(on)
	full = on and true or false
	ns.char.full = full
	Apply()
end

function Window.IsFull() return full end

-- its first size and place again
function Window.Reset()
	ns.char.window, ns.char.full, full = nil, false, false
	Apply()
end

bar:SetScript("OnDragStart", function() if not full and not ns.Get("locked") then frame:StartMoving() end end)
bar:SetScript("OnDragStop", Keep)
grip:SetScript("OnMouseDown", function() if not full and not ns.Get("locked") then frame:StartSizing("BOTTOMRIGHT") end end)
grip:SetScript("OnMouseUp", Keep)
frame:SetScript("OnSizeChanged", function() if placed then Fit() end end)

local events = CreateFrame("Frame")
events:RegisterEvent("DISPLAY_SIZE_CHANGED")
events:RegisterEvent("UI_SCALE_CHANGED")
events:SetScript("OnEvent", function() if placed then Apply() end end)

--------------------------------------------------------------------------------
-- the mouse
--------------------------------------------------------------------------------
-- the cursor, in px from the map's top left corner
function Window.Cursor()
	local x, y = GetCursorPosition()
	local s = area:GetEffectiveScale()
	return x / s - area:GetLeft(), area:GetTop() - y / s
end

-- where it is on the map, or nil outside it
function Window.CursorOnMap()
	local px, py = Window.Cursor()
	if px < 0 or py < 0 or px > view.w or py > view.h then return nil end
	return view:ToWorld(px, py)
end

area:SetScript("OnMouseWheel", function(_, delta)
	local px, py = Window.Cursor()
	view:ZoomAt(delta > 0 and WHEEL or 1 / WHEEL, px, py)
end)
function Window.Press(button)
	Window.CloseDrop()
	pressed, dragged = { Window.Cursor() }, false
	if button == "LeftButton" then drags = { pressed[1], pressed[2] } end
end
function Window.Release() drags = nil end
function Window.WasDragged() return dragged end

local function Moved()
	local px, py = Window.Cursor()
	return pressed and math.max(math.abs(px - pressed[1]), math.abs(py - pressed[2])) > STILL
end

-- the whole continent about that spot
function Window.ShowContinent(x, y)
	if ns.Geometry.WorldAt(x) ~= "azeroth" then return Window.ShowWorld(ns.Geometry.WorldAt(x)) end
	Window.GlideTo(x, y, view:Whole() * 2.6)
end

function Window.ShowZone(file)
	local x0, y0, x1, y1 = ns.Geometry.Rect(file)
	Window.ShowRect(x0, y0, x1, y1)
end

-- the whole of a world, the one on show if it isn't said
function Window.World() return ns.Geometry.WorldAt(view.x) end
function Window.ShowWorld(name)
	local b = ns.Geometry.WORLDS[name or Window.World()]
	Window.GlideTo((b[1] + b[3]) / 2, (b[2] + b[4]) / 2, 0)
end

-- from a zone to its continent, from there to the world, and from all of that to both of them
function Window.Out()
	if view:Times(view.target) > 4.2 then
		Window.ShowContinent(view.x, view.y)
	elseif view.target > view:MinScale() * 1.01 then
		Window.ShowWorld()
	else
		ns.Cosmic.Open()
	end
end

-- whether the mouse is on the map, not on a list or a menu over it
function Window.IsPointed()
	local f = GetMouseFocus()
	while f and f ~= area do f = f:GetParent() end
	return f ~= nil
end

-- the zone a click where the cursor is goes into, or nil
function Window.Aim()
	if view:Times(view.target) >= 7 then return end
	local x, y = Window.CursorOnMap()
	local zone = x and ns.Geometry.ZoneAt(x, y)
	if zone and view.target < Window.RectScale(ns.Geometry.Rect(zone)) * 0.95 then return zone end
end

-- as on the game's own map: a click goes into the zone, the right button out, the middle one to the player
local function Click(button)
	if button == "MiddleButton" then
		ns.Search.FindMe(true)
	elseif button == "RightButton" then
		Window.Out()
	else
		local zone = Window.Aim()
		if zone then Window.ShowZone(zone) end
	end
end
area:SetScript("OnMouseDown", function(_, button) Window.Press(button) end)
area:SetScript("OnMouseUp", function(_, button)
	local click = pressed and not dragged and not Moved()
	Window.Release()
	pressed = nil
	if click then Click(button) end
end)

--------------------------------------------------------------------------------
-- drawing
--------------------------------------------------------------------------------
-- fn() after the map has been drawn anew
function Window.OnDraw(fn) drawn[#drawn + 1] = fn end
-- fn(seconds) every frame it's open
function Window.OnTick(fn) ticks[#ticks + 1] = fn end
function Window.OnClosed(fn) closed[#closed + 1] = fn end
function Window.OnOpened(fn) opened[#opened + 1] = fn end
-- fn() when its size or full screen has changed
function Window.OnChanged(fn) changed[#changed + 1] = fn end
function Window.Redraw() dirty = true end

frame:SetScript("OnUpdate", function(_, dt)
	-- (let go outside the window, the map isn't told)
	if drags and not IsMouseButtonDown("LeftButton") then drags = nil end
	if drags then
		local px, py = Window.Cursor()
		if Moved() then dragged = true end
		if dragged and (px ~= drags[1] or py ~= drags[2]) then
			Window.following = nil
			view:Pan(px - drags[1], py - drags[2])
			drags[1], drags[2] = px, py
			dirty = true
		end
	end
	if view:Step(dt) then dirty = true end
	if dirty then
		dirty = ns.Layers.Draw(view)
		for _, fn in ipairs(drawn) do fn() end
	end
	for _, fn in ipairs(ticks) do fn(dt) end
end)

frame:SetScript("OnHide", function()
	drags, Window.following = nil, nil
	Keep()
	if placed then ns.char.last = { x = view.x, y = view.y, scale = view.target } end
	Window.CloseDrop()
	for _, fn in ipairs(closed) do fn() end
end)

-- the world that spot is in on show; true if it wasn't
local function Enter(x)
	local bounds = ns.Geometry.WORLDS[ns.Geometry.WorldAt(x)]
	if view.bounds == bounds then return false end
	view:Enter(bounds)
	return true
end

function Window.CenterOn(x, y, scale)
	scale = scale or view.target
	Enter(x)
	view:CenterOn(x, y, scale)
	dirty = true
end

-- fn() when something is about to be shown on the map
function Window.OnGoing(fn) going[#going + 1] = fn end

function Window.GlideTo(x, y, scale)
	for _, fn in ipairs(going) do fn() end
	Window.following = nil
	Enter(x)                                 -- (another world is there at once, whole, and then the spot in it)
	view:GlideTo(x, y, scale)
	dirty = true
end

-- keeps the player in the middle until the map is dragged
function Window.Follow(on)
	Window.following = on and ns.Units.PlayerPlace() ~= nil or nil
end
Window.OnTick(function()
	if not Window.following or view.scale ~= view.target then return end
	local x, y = ns.Units.PlayerPlace()
	if x and math.max(math.abs(x - view.x), math.abs(y - view.y)) * view.scale > 0.5 then      -- (half a px: smooth however close)
		view:CenterOn(x, y, view.scale)
		dirty = true
	end
end)

function Window.RectScale(x0, y0, x1, y1)
	return math.min(view.w / (x1 - x0), view.h / (y1 - y0), 24) * 0.9
end

-- the whole of a rectangle of the map, with some room round it
function Window.ShowRect(x0, y0, x1, y1)
	Window.GlideTo((x0 + x1) / 2, (y0 + y1) / 2, Window.RectScale(x0, y0, x1, y1))
end

local function Last()
	local last = ns.char.last
	if type(last) ~= "table" or not ns.IsNumber(last.x, 0, 1e4) or not ns.IsNumber(last.y, 0, 1e4) or not ns.IsNumber(last.scale, 0, 1e3) then return end
	local b = ns.Geometry.WORLDS[ns.Geometry.WorldAt(last.x)]
	if last.x >= b[1] and last.x <= b[3] and last.y >= b[2] and last.y <= b[4] then return last.x, last.y, last.scale end
end

function Window.Open()
	if not placed then
		full = ns.char.full == true
		Apply()
	end
	local x, y, scale
	if ns.Get("openAt") == "player" then
		x, y = ns.Position.Player(true)
		scale = OPEN_SCALE
		-- (in a cave, with it up)
		if x and IsIndoors() then scale = ns.Under.Scale(view, x, y) or scale end
	end
	if not x then
		x, y, scale = Last()
		-- (never on a world the player isn't in)
		local home = ns.Position.InWorld() and ns.Geometry.WorldAt((ns.Geometry.Rect(ns.Position.Home())))
		if not x or home and home ~= ns.Geometry.WorldAt(x) then
			local b = ns.Geometry.WORLDS[home or "azeroth"]
			x, y, scale = (b[1] + b[3]) / 2, (b[2] + b[4]) / 2, 0      -- (all of it)
		end
	end
	Window.CenterOn(x, y, scale)
	frame:Show()
	ns.Explored.Start()
	for _, fn in ipairs(opened) do fn() end
end

function Window.Close() frame:Hide() end
function Window.IsOpen() return frame:IsShown() end

local function Limit()
	view.times = ns.Get("closest")
	view.max = ns.Get("terrain") and CLOSEST or CLOSEST_PAINTED
	view:Resize(view.w, view.h)
	dirty = true
end
ns.OnLoaded(Limit)
ns.OnSetting("terrain", Limit)
ns.OnSetting("closest", Limit)
ns.OnSetting("questLog", function() if placed then Fit() end end)
ns.OnSetting("unexplored", Window.Redraw)
ns.OnSetting("placeNames", Window.Redraw)
view.closer = ns.Under.Closest
ns.OnSetting("caves", Limit)
ns.OnSetting("scale", function() if placed then Apply() end end)
ns.Explored.OnChange(Window.Redraw)
