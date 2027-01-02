-- Where a quest is done, shaded blue as the game's own map does (upstream's PadView.lua, WorldMapFrame.lua's quest blobs).
-- The game shades it with a frame of its own kind, which would make the map it's in one nobody can open in a fight, and
-- draws it for one place on the screen only. So that frame stays off the screen, and is asked where the area is: the map
-- draws it itself, with the game's pictures.

local _, ns = ...

local Areas = {}
ns.Areas = Areas

local Window = ns.Window
local INSIDE = "Interface\\WorldMap\\UI-QuestBlob-Inside"
local RIM = "Interface\\AddOns\\OpenMap\\Media\\Marks\\QuestRim"      -- the game's edge for them, clear all round, so it can lie at any slant
local FILL, EDGE = 128 / 255, 192 / 255      -- as the game's own map has them
local WIDTH, HEIGHT = 1002, 668              -- a zone's map
local ROW, STEP, HALVES = 6, 8, 7            -- px of that map: how close it's asked at first, and how often an edge is halved to find it
local FINE = 48                              -- ... then this many rows and columns over where the area is, however small
local STRIP = 2                              -- px of the screen: a strip's height
local WIDE, AT, ENDS = 9, 0.36, 62 / 64      -- px the edge's picture is across; where on it the area ends; how much of its length isn't its ends
local TRIES = 5                              -- ticks an area's asked for before giving up: the game may need a frame to have it

local shade = CreateFrame("Frame", nil, Window.canvas)
shade:SetAllPoints(Window.canvas)
shade:SetFrameLevel(ns.Layers.top)
local strips, rims, probe = {}, {}, nil
local shapes, tries = {}, {}                 -- by quest, map and what's done of it
Areas.strips, Areas.rims, Areas.shade = strips, rims, shade

local function Probe()
	if probe == nil and not InCombatLockdown() then
		local ok, made = pcall(CreateFrame, "QuestPOIFrame")
		probe = ok and made and made.DrawQuestBlob and made.UpdateMouseOverTooltip and made or false
		if probe then
			probe:SetWidth(WIDTH)
			probe:SetHeight(HEIGHT)
			probe:SetPoint("TOP", UIParent, "BOTTOM", 0, -100)
			probe:SetFillTexture(INSIDE)
			probe:SetBorderTexture("Interface\\WorldMap\\UI-QuestBlob-Outside")
			probe:Show()
		end
	end
	return probe
end

local function Inside(px, py)
	local _, goals = probe:UpdateMouseOverTooltip(px / WIDTH, py / HEIGHT)
	return goals ~= nil
end

-- the edge between a place that's in it and one that isn't
local function Between(inside, out, py, is)
	for _ = 1, HALVES do
		local mid = (inside + out) / 2
		if (is or Inside)(mid, py) then inside = mid else out = mid end
	end
	return inside
end

-- the rows of a part of the map (left, top, right, bottom), each with its stretches of the area, { from, to, ... }
local function Scan(l, t, r, b, step, row)
	local rows, any = {}, false
	for n = 0, math.ceil((b - t) / row) do
		local py, line, was = t + n * row, {}, false
		for m = 0, math.ceil((r - l) / step) do
			local px = l + m * step
			local is = Inside(px, py)
			if is ~= was then line[#line + 1] = is and (m > 0 and Between(px, px - step, py) or px) or Between(px - step, px, py) end
			was = is
		end
		if was then line[#line + 1] = r end
		rows[n], any = line, any or #line > 0
	end
	return any and rows
end

-- the points of a line that matter: the rest are within `near` of what's left
local function Simple(line, near)
	local keep = { [1] = true, [#line] = true }
	local function Look(a, b)
		local ax, ay = line[a][1], line[a][2]
		local dx, dy = line[b][1] - ax, line[b][2] - ay
		local long, most, far = math.max(1e-6, math.sqrt(dx * dx + dy * dy)), near, nil
		for i = a + 1, b - 1 do
			local off = math.abs((line[i][1] - ax) * dy - (line[i][2] - ay) * dx) / long
			if off > most then most, far = off, i end
		end
		if far then
			keep[far] = true
			Look(a, far)
			Look(far, b)
		end
	end
	Look(1, #line)
	local out = {}
	for i, p in ipairs(line) do if keep[i] then out[#out + 1] = p end end
	return out
end

-- the outlines of what's in those rows: { right = points down that side, left = points up the other }
local function Outlines(rows, t, step, row)
	local parts, open = {}, {}
	-- (where a part ends between two rows: its tip)
	local function Tip(seg, n, side)
		local mid, py = (seg[1] + seg[2]) / 2, t + n * row
		return { mid, Between(0, 1, py, function(at) return Inside(mid, py + side * at * row) end) * side * row + py }
	end
	for n = 0, #rows + 1 do
		local line, now = rows[n] or {}, {}
		for i = 1, #line, 2 do
			local seg, part = { line[i], line[i + 1] }, nil
			for _, p in ipairs(open) do
				if not p.taken and p.seg[1] <= seg[2] and p.seg[2] >= seg[1] then
					part = p
					break
				end
			end
			if part then
				part.taken = true
			else
				part = { l = {}, r = {} }
				parts[#parts + 1] = part
				local above = false                  -- (split off another: no tip)
				for _, p in ipairs(open) do above = above or p.seg[1] <= seg[2] and p.seg[2] >= seg[1] end
				if not above and n > 0 then
					local tip = Tip(seg, n, -1)
					part.l[1], part.r[1] = tip, tip
				end
			end
			part.seg = seg
			part.l[#part.l + 1], part.r[#part.r + 1] = { seg[1], t + n * row }, { seg[2], t + n * row }
			now[#now + 1] = part
		end
		for _, p in ipairs(open) do
			if not p.taken then
				local below = false                  -- (run into another: no tip)
				for i = 1, #line, 2 do below = below or p.seg[1] <= line[i + 1] and p.seg[2] >= line[i] end
				if not below and n <= #rows then
					local tip = Tip(p.seg, n - 1, 1)
					p.l[#p.l + 1], p.r[#p.r + 1] = tip, tip
				end
			end
		end
		for _, p in ipairs(now) do p.taken = nil end
		open = now
	end
	local out = {}
	for _, p in ipairs(parts) do
		if #p.l > 1 then
			local left, up = Simple(p.l, step / 3), {}
			for i = #left, 1, -1 do up[#up + 1] = left[i] end
			out[#out + 1] = { right = Simple(p.r, step / 3), left = up }
		end
	end
	return out
end

-- the drawn area's outlines, in the map's px
local function Find()
	local rows = Scan(0, 0, WIDTH, HEIGHT, STEP, ROW)
	if not rows then return nil end
	local l, t, r, b = WIDTH, HEIGHT, 0, 0
	for n, line in pairs(rows) do
		if #line > 0 then l, r, t, b = math.min(l, line[1]), math.max(r, line[#line]), math.min(t, n * ROW), math.max(b, n * ROW) end
	end
	l, t, r, b = math.max(0, l - STEP), math.max(0, t - ROW), math.min(WIDTH, r + STEP), math.min(HEIGHT, b + ROW)
	local step, row = (r - l) / FINE, (b - t) / FINE
	rows = Scan(l, t, r, b, step, row)
	return rows and Outlines(rows, t, math.min(step, row), row)
end

-- where a quest's place's quest is in the log now: the list of them is made anew a moment after the log changes. Nil if it isn't
function Areas.Index(at)
	local function Is(i) return select(9, GetQuestLogTitle(i)) == at.id end
	if Is(at.index) then return at.index end
	for i = 1, (GetNumQuestLogEntries()) do if Is(i) then return i end end
end

-- the area of a quest's place (Goals.lua's list), or nil; and whether it's worth asking again
local function Shape(at)
	if at.shape then return at.shape end         -- (the list is made anew when the log changes)
	local index, done = Areas.Index(at), {}
	if not index then return nil, false end
	for j = 1, GetNumQuestLeaderBoards(index) do done[j] = select(3, GetQuestLogLeaderBoard(j, index)) and 1 or 0 end
	local key = at.id .. ":" .. at.map .. ":" .. table.concat(done)
	if shapes[key] then
		at.shape = shapes[key]
		return at.shape
	end
	if (tries[key] or 0) >= TRIES or not Probe() then return nil, false end
	local found
	local could = ns.Position.OnMaps({ [at.map] = true }, function(name, floor)
		probe:DrawQuestBlob(at.id, true)
		found = Find()
		if found then
			local x0, y0 = ns.Geometry.FromZone(name, 0, 0, floor)
			local x1, y1 = ns.Geometry.FromZone(name, 1, 1, floor)
			shapes[key] = x0 and x1 and { parts = found, x = x0, y = y0, w = (x1 - x0) / WIDTH, h = (y1 - y0) / HEIGHT }
		end
	end)
	if could then tries[key] = (tries[key] or 0) + 1 end
	-- (left drawn till it's been asked in vain: it may only have it once it's been on a frame)
	if found or (tries[key] or 0) >= TRIES then probe:DrawQuestBlob(at.id, false) end
	return shapes[key], (tries[key] or 0) < TRIES
end

local function Texture(all, n, file, alpha)
	local tex = all[n]
	if not tex then
		tex = shade:CreateTexture(nil, all == rims and "OVERLAY" or "ARTWORK")
		tex:SetTexture(file)
		tex:SetAlpha(alpha)
		all[n] = tex
	end
	tex:Show()
	return tex
end

-- where an outline is crossed at a height, from left to right (the same table each time: it's asked for every strip)
local crossed = {}
local function Across(points, y)
	local n, a = 0, points[#points]
	for _, b in ipairs(points) do
		if (a[2] <= y) ~= (b[2] <= y) then
			n = n + 1
			crossed[n] = a[1] + (b[1] - a[1]) * (y - a[2]) / (b[2] - a[2])
		end
		a = b
	end
	for i = #crossed, n + 1, -1 do crossed[i] = nil end
	table.sort(crossed)
	return crossed
end

-- fills it in strips (their ends lie under its edge)
local function Fill(points, view, n)
	local top, bottom = view.h, 0
	for _, p in ipairs(points) do top, bottom = math.min(top, p[2]), math.max(bottom, p[2]) end
	top, bottom = math.max(0, top), math.min(view.h, bottom)
	for y = top, bottom - 0.01, STRIP do
		local high = math.min(STRIP, bottom - y)
		local row = Across(points, y + high / 2)
		for i = 1, #row - 1, 2 do
			local l, r = math.max(0, row[i]), math.min(view.w, row[i + 1])
			if r > l then
				n = n + 1
				local tex = Texture(strips, n, INSIDE, FILL)
				tex:SetPoint("TOPLEFT", shade, "TOPLEFT", l, -y)
				tex:SetWidth(r - l)
				tex:SetHeight(high)
			end
		end
	end
	return n
end

-- its edge from a to b, the outside on the left of that way: a slanted picture is the box round it, with the picture's
-- corners turned in it (as TaxiFrame.lua's lines)
local function Rim(a, b, n)
	local dx, dy = b[1] - a[1], b[2] - a[2]
	local long = math.sqrt(dx * dx + dy * dy)
	if long < 0.1 then return n end
	dx, dy = dx / long, dy / long
	local ox, oy = dy, -dx                       -- outwards
	local half, off = long / 2 / ENDS, (0.5 - AT) * WIDE
	local w, h = math.abs(dx) * half + math.abs(ox) * WIDE / 2, math.abs(dy) * half + math.abs(oy) * WIDE / 2
	local function At(x, y) return 0.5 + (x * dx + y * dy) / (2 * half), 0.5 + (x * ox + y * oy) / WIDE end
	local lu, lv = At(-w, -h)
	local mu, mv = At(-w, h)
	local ru, rv = At(w, -h)
	n = n + 1
	local tex = Texture(rims, n, RIM, EDGE)
	tex:SetTexCoord(lu, lv, mu, mv, ru, rv, At(w, h))
	tex:SetPoint("CENTER", shade, "TOPLEFT", (a[1] + b[1]) / 2 + ox * off, -((a[2] + b[2]) / 2 + oy * off))
	tex:SetWidth(2 * w)
	tex:SetHeight(2 * h)
	return n
end

local function Paint(shape, view, n, m)
	local function Place(line)
		local out = {}
		for i, p in ipairs(line) do out[i] = { view:ToScreen(shape.x + p[1] * shape.w, shape.y + p[2] * shape.h) } end
		return out
	end
	for _, part in ipairs(shape.parts) do
		local round, left = Place(part.right), Place(part.left)
		for _, side in ipairs({ round, left }) do
			for i = 2, #side do m = Rim(side[i - 1], side[i], m) end
		end
		for _, p in ipairs(left) do round[#round + 1] = p end
		n = Fill(round, view, n)
	end
	return n, m
end

-- shades the area of each of those places; true if one's still to come
function Areas.Draw(places, view, alpha)
	local n, m, waiting = 0, 0, false
	for _, at in ipairs(places) do
		local shape, more = Shape(at)
		if shape then n, m = Paint(shape, view, n, m) else waiting = waiting or more end
	end
	shade:SetAlpha(alpha)
	for i = n + 1, #strips do strips[i]:Hide() end
	for i = m + 1, #rims do rims[i]:Hide() end
	return waiting
end

-- the server may have sent more of them
function Areas.Again() tries = {} end
