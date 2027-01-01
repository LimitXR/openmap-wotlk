-- The player's arrow, their group, by class colour, with their names under the cursor, and their body while they're dead.

local _, ns = ...

local Units = {}
ns.Units = Units

local ARROW, DOT = 32, 28                    -- (the dot itself is a little over half of its picture)
local CORPSE = 18                            -- upstream's is 24 (Map/PadView.lua); the picture is as there: the game's tombstone
local GROUP_EVERY, FAR_EVERY = 0.5, 2        -- seconds between looks for the group on the player's map, and anywhere
local REACH = 10                             -- px from a dot its name shows

local Window, Look = ns.Window, ns.Look
local layer = CreateFrame("Frame", nil, Window.canvas)
layer:SetAllPoints(Window.canvas)
layer:SetFrameLevel(ns.Layers.top + 6)          -- (over the quests' icons)
local arrow = layer:CreateTexture(nil, "OVERLAY")
arrow:SetTexture("Interface\\Minimap\\MinimapArrow")
arrow:Hide()
Units.arrow = arrow

local corpse = layer:CreateTexture(nil, "ARTWORK")
corpse:SetTexture("Interface\\Minimap\\POIIcons")
corpse:SetTexCoord(0.56640625, 0.6328125, 0.00390625, 0.0703125)      -- (its tombstone)
corpse:SetWidth(CORPSE)
corpse:SetHeight(CORPSE)
corpse:Hide()
Units.corpse = corpse

local px, py, facing                         -- the player's last place known
local dots, spare = {}, {}                   -- unit -> its dot
Units.dots = dots

-- turns the picture: each corner shows what lay there before the turn
function Units.Turn(tex, a)
	local c, s = math.cos(a), math.sin(a)
	local function At(x, y) return 0.5 + x * c - y * s, 0.5 + x * s + y * c end
	local ulx, uly = At(-0.5, -0.5)
	local llx, lly = At(-0.5, 0.5)
	local urx, ury = At(0.5, -0.5)
	local lrx, lry = At(0.5, 0.5)
	tex:SetTexCoord(ulx, uly, llx, lly, urx, ury, lrx, lry)
end
local function Turn(a) Units.Turn(arrow, a) end

local function Put(tex, x, y)
	local sx, sy = Window.view:ToScreen(x, y)
	tex:ClearAllPoints()
	tex:SetPoint("CENTER", layer, "TOPLEFT", sx, -sy)
	tex:Show()
end

local function Place()
	if px and ns.Get("playerArrow") then
		arrow:SetWidth(ARROW * ns.Get("arrowSize"))
		arrow:SetHeight(ARROW * ns.Get("arrowSize"))
		Put(arrow, px, py)
		Turn(facing)
	else
		arrow:Hide()
	end
	for _, dot in pairs(dots) do
		dot:SetWidth(DOT * ns.Get("iconSize"))
		dot:SetHeight(DOT * ns.Get("iconSize"))
		Put(dot, dot.x, dot.y)
	end
	if corpse.x then Put(corpse, corpse.x, corpse.y) else corpse:Hide() end
end
Window.OnDraw(Place)
for _, key in ipairs({ "playerArrow", "arrowSize", "iconSize" }) do ns.OnSetting(key, Place) end

local function ReadCorpse()
	corpse.x, corpse.y = ns.Position.Corpse()
	if corpse.x then Put(corpse, corpse.x, corpse.y) else corpse:Hide() end
end

local function Drop(unit)
	dots[unit]:Hide()
	spare[#spare + 1] = dots[unit]
	dots[unit] = nil
end

-- a dot of the group on a frame, and whose it is
function Units.NewDot(on)
	local dot = on:CreateTexture(nil, "ARTWORK")
	dot:SetTexture("Interface\\Minimap\\PartyRaidBlips")
	dot:SetTexCoord(0.125, 0.25, 0.25, 0.5)      -- (the white one)
	return dot
end
function Units.Colour(dot, unit)
	local _, class = UnitClass(unit)
	local colour = RAID_CLASS_COLORS[class or ""] or { r = 1, g = 1, b = 1 }
	dot.name, dot.colour = UnitName(unit), colour
	dot:SetVertexColor(colour.r, colour.g, colour.b)
	Look.Size(dot, DOT * ns.Get("iconSize"))
end
function Units.ArrowSize() return ARROW * ns.Get("arrowSize") end

local function ReadGroup(far)
	local found, units = ns.Position.Group(far)
	local here = {}
	for _, unit in ipairs(units) do here[unit] = true end
	for unit in pairs(dots) do
		if not here[unit] or (far and not found[unit]) then Drop(unit) end
	end
	for unit, at in pairs(found) do
		local dot = dots[unit] or table.remove(spare) or Units.NewDot(layer)
		dots[unit] = dot
		dot.x, dot.y = at[1], at[2]
		Units.Colour(dot, unit)
		Put(dot, dot.x, dot.y)
	end
end

-- the names under the cursor
local named
local function Name()
	local cx, cy = Window.Cursor()
	local names = {}
	if cx >= 0 and cy >= 0 and cx <= Window.view.w and cy <= Window.view.h then
		for _, dot in pairs(dots) do
			local sx, sy = Window.view:ToScreen(dot.x, dot.y)
			if (sx - cx) ^ 2 + (sy - cy) ^ 2 <= REACH ^ 2 then names[#names + 1] = dot end
		end
		if corpse.x then
			local sx, sy = Window.view:ToScreen(corpse.x, corpse.y)
			if (sx - cx) ^ 2 + (sy - cy) ^ 2 <= (CORPSE / 2) ^ 2 then
				names[#names + 1] = { name = CORPSE_RED, colour = { r = 1, g = 1, b = 1 } }
			end
		end
	end
	Units.Say(names)
end

-- those dots' names in the tooltip, at the cursor; none: takes it away
function Units.Say(names)
	local text = ""
	if #names > 0 then
		table.sort(names, function(a, b) return (a.name or "") < (b.name or "") end)
		for _, dot in ipairs(names) do text = text .. (dot.name or "") .. "," end
	end
	if text == (named or "") then return end
	if text == "" then
		GameTooltip:Hide()
		named = nil
		return
	end
	named = text
	GameTooltip:SetOwner(Window.area, "ANCHOR_CURSOR")
	for _, dot in ipairs(names) do GameTooltip:AddLine(dot.name, dot.colour.r, dot.colour.g, dot.colour.b) end
	GameTooltip:Show()
end

function Units.PlayerPlace() return px, py end

local sinceGroup, sinceFar, sinceCorpse
local function Forget()
	sinceGroup, sinceFar, sinceCorpse = GROUP_EVERY, FAR_EVERY, FAR_EVERY
	corpse.x, corpse.y = nil, nil
	px, py, facing = nil, nil, nil           -- (they may be far away by the next time)
	for unit in pairs(dots) do Drop(unit) end
	if named then
		named = nil
		GameTooltip:Hide()
	end
end
Forget()
Window.OnClosed(Forget)

Window.OnTick(function(dt)
	if not Window.canvas:IsShown() then return end      -- (a dungeon's map is up: Dungeons.lua has its own)
	-- which way they face doesn't hang on the selected map: turned every frame
	if px then
		local now = GetPlayerFacing() or 0
		if now ~= facing then
			facing = now
			Turn(now)
		end
	end
	sinceGroup, sinceFar = sinceGroup + dt, sinceFar + dt
	-- (every frame: close up, in a cave most of all, they'd be seen to jump)
	local x, y, f = ns.Position.Player()
	-- (not found while Blizzard's map is on another zone, or between looks: the last place stands)
	if x or (ns.Position.CanSelect() and not ns.Position.InWorld()) then
		if x ~= px or y ~= py then
			local there = px and x
			px, py, facing = x, y, f
			if there and ns.Get("playerArrow") then Put(arrow, px, py) else Place() end
		end
	end
	sinceCorpse = sinceCorpse + dt
	if sinceCorpse >= FAR_EVERY then
		sinceCorpse = 0
		ReadCorpse()
	end
	if not ns.Get("group") then
		for unit in pairs(dots) do Drop(unit) end
		sinceFar = FAR_EVERY
	elseif sinceGroup >= GROUP_EVERY then
		sinceGroup = 0
		local far = sinceFar >= FAR_EVERY
		if far then sinceFar = 0 end
		ReadGroup(far)
	end
	Name()
end)
