-- The continents' and seas' names, where Blizzard's maps letter them, in English or Spanish: pictures (names.py makes
-- them), so they grow and move with the map as one. The art under them has none of its own.

local _, ns = ...

local Names = {}
ns.Names = Names

local MEDIA = "Interface\\AddOns\\OpenMap\\Media\\Names\\"
local OUT = { land = { 3, 4 }, sea = { 3.5, 5 } }     -- when they go, in times the whole map's view (as upstream's)
local EDGE = 1 / 512
local list = ns.Labels[GetLocale():sub(1, 2)] or ns.Labels.en
local pieces = {}                            -- each one's pieces' names

-- sheet: Layers.lua's, for them
function Names.Draw(view, times, sheet)
	local size, world = ns.Labels.size, ns.Geometry.WorldAt(view.x)
	for _, label in ipairs(list) do
		local out = OUT[label[2]]
		local alpha = 1 - math.max(0, math.min(1, (times - out[1]) / (out[2] - out[1])))
		if alpha > 0 and ns.Geometry.WorldAt(label[3]) == world then
			local keys = pieces[label]
			if not keys then
				keys = {}
				for n = 0, label[5] * label[6] - 1 do keys[n] = label[1] .. "_" .. math.floor(n / label[6]) .. "_" .. n % label[6] end
				pieces[label] = keys
			end
			for i = 0, label[5] - 1 do
				for j = 0, label[6] - 1 do
					local name = keys[i * label[6] + j]
					local tex = sheet.all[name]
					if tex == nil then tex = sheet:Get(name, MEDIA .. name, 4) end
					if tex then
						if not tex.cut then
							tex.cut = true
							tex:SetTexCoord(EDGE, 1 - EDGE, EDGE, 1 - EDGE)
						end
						sheet:Alpha(tex, alpha)
						local x, y = label[3] + i * size, label[4] + j * size
						sheet:Place(tex, view, x, y, x + size, y + size)
					end
				end
			end
		end
	end
end
