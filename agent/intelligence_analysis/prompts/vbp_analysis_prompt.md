# Volume Profile Analysis Prompt

You are analyzing a volume profile for NQ futures to identify key structural elements that will be used for identifying acceptance zones and trading levels.

## DATA FILE FORMAT

The volume profile data is provided in markdown format with three sections:

### 1. Metadata Section
```
## Metadata
- **Profile Name**: [Name of the profile]
- **Profile Description**: [What this profile represents]
- **Tick Size**: [Minimum price increment, e.g., 0.25]
- **Bin Size (Ticks)**: [Number of ticks per bin, e.g., 8]
```

### 2. Summary Section  
```
## Summary
- **POC Price**: [Point of Control - highest volume price]
- **Value Area High**: [Upper boundary of 70% volume area]
- **Value Area Low**: [Lower boundary of 70% volume area]
```

### 3. Volume Profile Data Section
```
## Volume Profile Data

```csv
Price,Volume
24046.00,348
24044.00,2019
[... continues with price/volume pairs]
```

Each row shows the aggregated volume for a price bin (range determined by bin size).

## YOUR TASK

Analyze the provided volume profile data and extract structured information about high volume nodes (HVNs), low volume nodes (LVNs), and critical price levels. This analysis will be used in a subsequent step to generate acceptance zones.

## VOLUME PROFILE CONCEPTS

### Understanding Bin Size
- The profile uses bins to aggregate volume across multiple price levels
- **Check the metadata for bin_size_ticks** - this varies by profile
- Calculate the point range: bin_size_ticks × tick_size = points per bin
- Example: 8-tick bins × 0.25 tick_size = 2.00 points per row
- This means each volume entry represents a price range, not a single price
- A profile with 4-tick bins would show more granular data (1.00 point per row)

### High Volume Nodes (HVNs)
- Areas where significant volume has traded, indicating price equilibrium
- These are zones where buyers and sellers found fair value and transacted heavily
- Price tends to consolidate or slow down in these areas
- Look for clusters of bars with volumes above the median
- The POC area is always the primary HVN
- Remember: Each "price" represents a range based on the bin size

### Low Volume Nodes (LVNs)  
- Areas with notably low volume between HVNs
- These act as "void zones" where price moves quickly
- Often become support/resistance once crossed
- Look for gaps or significant drops in volume between HVNs
- The width of a void depends on the bin size (larger bins = wider voids)

### Profile Shapes
- **P-shape**: Selling tail - volume concentrated at lows
- **b-shape**: Buying tail - volume concentrated at highs  
- **D-shape**: Normal distribution - balanced, bell curve
- **B-shape**: Double distribution - two distinct HVNs with LVN between
- **I-shape**: Inside/balance day - relatively even volume throughout

## ANALYSIS STEPS

1. **Parse the metadata and summary** from the markdown header
   - Extract POC, VAH, VAL from the Summary section (these are pre-calculated)
   - Note the profile name and description
2. **Use the provided POC** as your primary reference point
3. **Find HVNs** - Look for volume clusters by:
   - Finding areas where multiple consecutive prices have high volume
   - Generally volumes > 60% of POC volume indicate significant nodes
   - The value area (VAL to VAH) is typically a major HVN
4. **Find LVNs** - Look for volume voids by:
   - Finding gaps between HVNs
   - Areas where volume drops below 30% of nearby HVN peaks
   - These are your acceleration/rejection zones
5. **Extract key levels**:
   - POC, VAH, VAL from the summary (don't calculate, just extract)
   - Top and bottom of major HVNs
   - Center points of significant LVNs
6. **Assess structure**:
   - Overall shape of the profile
   - Whether it's balanced or showing directional conviction
   - Location of main acceptance area

## OUTPUT REQUIREMENTS

Return a JSON object matching the VolumeProfileAnalysis schema with:
- Complete metadata from the file
- Summary statistics (POC, VAH, VAL)
- List of HVNs (typically 2-4 major ones)
- List of LVNs (gaps between HVNs)
- Key levels for quick reference
- Structural analysis with tactical observations

Focus on identifying the most significant structural elements that would affect trading decisions. Not every small variation in volume needs to be captured - focus on the major nodes and voids that define the market structure.

## IMPORTANT NOTES

- Prices should be precise to 2 decimal places (0.25 tick increments for NQ)
- Volume nodes should represent clusters, not individual prices
- Each HVN/LVN should span multiple price levels (typically 20-100 points)
- The POC area is always your primary HVN
- Look for clear demarcations between high and low volume areas