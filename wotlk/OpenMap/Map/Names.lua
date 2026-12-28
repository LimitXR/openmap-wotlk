-- The continents' and seas' names, lettered live where Blizzard's maps letter them (upstream's Map/Stitch.lua, Letter):
-- dark ink, small capitals under a capital initial, set wide, in a soft light halo. The art under them has none
-- of its own, so they're in the player's language.

local _, ns = ...

local Names = { list = {} }
ns.Names = Names
local L = ns.L

local UNITS = 4                              -- font units per map unit
local CAP, MIDDLE = 0.69, 0.36               -- Friz Quadrata's capital height, and the middle of its letters' box, in font sizes
local SMALL = 0.78                           -- small capitals, to the capitals
local TRACK = 0.1                            -- the least letter spacing, in capital heights
local WIDEST = 0.9                           -- ... and the most (a short word on a long line)
local SPACE = 0.4                            -- a word space, when the words don't fit the art's lines
local HALO = { { 0.07, 1 }, { 0.15, 0.45 } } -- copies behind the ink: how far off (capital heights), and how strong
local TAPS = 8
local STYLE = {
	land = { ink = { 78, 44, 12 }, glow = { 243, 189, 81 }, strength = 0.7, out = { 3, 4 } },
	sea = { ink = { 66, 60, 44 }, glow = { 168, 172, 152 }, strength = 0.35, out = { 3.5, 5 } },
}
local STEP = 1.03                            -- (the client makes its letters again at each new size: not for less than this)

-- the words on the art's lines: one each; more go together, so the longest line is as short as can be; fewer leave
-- the first lines out
function Names.Lines(label, text)
	local words, best = {}, nil
	for word in text:gmatch("%S+") do words[#words + 1] = word end
	local n = math.min(#words, #label.lines)
	local function Split(from, left, lines, longest)
		if best and longest >= best.longest then return end
		if left == 0 then
			if from > #words then best = { longest = longest, unpack(lines) } end
			return
		end
		for to = from, #words - left + 1 do
			local line = table.concat(words, " ", from, to)
			local more = { unpack(lines) }
			more[#more + 1] = line
			Split(to + 1, left - 1, more, math.max(longest, #line))
		end
	end
	Split(1, n, {}, 0)
	local out = {}
	for i = 1, n do out[i] = { label.lines[#label.lines - n + i], best[i] } end
	return out
end

-- a letter's capital: the accented and the Cyrillic ones too, which string.upper leaves as they are
function Names.Upper(char)
	local a, b = char:byte(1, 2)
	if not b then return char:upper() end
	if a == 195 and b >= 160 and b <= 190 and b ~= 183 then return string.char(195, b - 32) end
	if a == 208 and b >= 176 then return string.char(208, b - 32) end
	if a == 209 and b <= 143 then return string.char(208, b + 32) end
	if a == 209 and b == 145 then return string.char(208, 129) end
	return char
end

local function Letters(frame, layer, char, size, colour, alpha)
	local fs = frame:CreateFontString(nil, layer)
	fs:SetFont(STANDARD_TEXT_FONT, size)
	fs:SetText(char)
	fs:SetTextColor(colour[1] / 255, colour[2] / 255, colour[3] / 255, alpha)
	return fs
end

local function Letter(frame, label, text)
	local style = STYLE[label.fade]
	for _, set in ipairs(Names.Lines(label, text)) do
		local line, words = set[1], set[2]
		local left, right, foot, cap = line[1] * UNITS, line[2] * UNITS, line[3] * UNITS, line[4] * UNITS
		local glyphs, width, first = {}, 0, true
		for char in words:gmatch("[%z\1-\127\194-\244][\128-\191]*") do
			if char == " " then
				glyphs[#glyphs + 1] = { w = SPACE * cap }
				first = true
			else
				local size = cap / CAP * (first and Names.Upper(char) == char and 1 or SMALL)
				local fs = Letters(frame, "OVERLAY", Names.Upper(char), size, style.ink, 0.9)
				glyphs[#glyphs + 1] = { fs = fs, size = size, w = fs:GetStringWidth() }
				first = false
			end
			width = width + glyphs[#glyphs].w
		end
		local gaps = #glyphs - 1
		local track = gaps > 0 and math.max(TRACK * cap, math.min(WIDEST * cap, (right - left - width) / gaps)) or 0
		local x = (left + right) / 2 - (width + track * gaps) / 2
		for _, g in ipairs(glyphs) do
			if g.fs then
				local y = -foot + MIDDLE * g.size
				g.fs:SetPoint("LEFT", frame, "TOPLEFT", x, y)
				for _, ring in ipairs(HALO) do
					-- (each copy's shadow is the one opposite: half as many letters to make)
					local off, alpha = ring[1] * cap, math.min(1, ring[2] * style.strength / TAPS * 2)
					for i = 1, TAPS / 2 do
						local angle = (i - 1) / TAPS * 2 * math.pi
						local dx, dy = off * math.cos(angle), off * math.sin(angle)
						local copy = Letters(frame, "ARTWORK", g.fs:GetText(), g.size, style.glow, alpha)
						copy:SetShadowColor(style.glow[1] / 255, style.glow[2] / 255, style.glow[3] / 255, alpha)
						copy:SetShadowOffset(-2 * dx, -2 * dy)
						copy:SetPoint("LEFT", frame, "TOPLEFT", x + dx, y + dy)
					end
				end
			end
			x = x + g.w + track
		end
	end
end

function Names.Create(canvas, level)
	for i, label in ipairs(ns.Labels) do
		Names.list[i] = { label = label, canvas = canvas, level = level }
	end
end

-- one name's letters are made in a frame; true if there are more to make
function Names.Draw(view, times)
	local made, more = false, false
	for _, name in ipairs(Names.list) do
		local out = STYLE[name.label.fade].out
		local alpha = 1 - math.max(0, math.min(1, (times - out[1]) / (out[2] - out[1])))
		if alpha > 0 and not name.frame then
			if made then
				more = true
			else
				made = true
				local frame = CreateFrame("Frame", nil, name.canvas)
				frame:SetFrameLevel(name.level)
				frame:SetWidth(1)
				frame:SetHeight(1)
				name.text = name.label.text and L[name.label.text] or select(name.label.continent, GetMapContinents()) or ""
				Letter(frame, name.label, name.text)
				name.frame = frame
			end
		end
		local frame = name.frame
		if frame then
			if alpha > 0 then
				local size = view.scale / UNITS
				if not name.size or size > name.size * STEP or size < name.size / STEP or view.scale == view.target then
					if name.size ~= size then frame:SetScale(size) end
					name.size = size
				end
				-- (its middle stays where it goes, whichever of the two sizes it has)
				local line = name.label.lines[1]
				local cx, cy = (line[1] + line[2]) / 2, line[3]
				local px, py = view:ToScreen(cx, cy)
				frame:ClearAllPoints()
				frame:SetPoint("TOPLEFT", name.canvas, "TOPLEFT", px / name.size - cx * UNITS, -(py / name.size - cy * UNITS))
				frame:SetAlpha(alpha)
				frame:Show()
			else
				frame:Hide()
			end
		end
	end
	return more
end
