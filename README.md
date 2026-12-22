<picture>
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="banner/dark-still.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="banner/light-still.svg">
  <source media="(prefers-color-scheme: dark)" srcset="banner/dark.svg">
  <img src="banner/light.svg" width="100%" alt="Ermal Belul, operations research scientist, PhD. Animation: ten products move between storage slots until items ordered together sit close. Travel falls from 282 to 156, and none of the 3,628,800 possible layouts is shorter.">
</picture>

I turn industrial decisions into optimization models and check that the answers hold: against solver bounds, against a second solver, and on orders the model has not seen.

My PhD is in operations research and computer science, from Université de Technologie de Compiègne (Heudiasyc lab) with the intralogistics company Savoye. I defended it in November 2026. I now do research in operations research, machine learning and AI at 5 Degrés.

## Selected work

### Warehouse slots that can merge

A warehouse decides which product goes in which slot. My model also decides the slot sizes, by merging neighbouring slots for products that need more room.

On a site with 1,543 products and 3,285 locations, I solved the full model to proven optimality with HiGHS (4.84 million binary variables, about one hour). The optimal layout has a 24.5% lower cost index and 12.0% less modelled handling energy than the layout the client had deployed. Both figures come from my thesis. They are computed on recorded data, and the layout has not been installed.

The paper won the Best Graduate Student Paper Award at CIE53 in 2026.

### The banner above

The animation is a solved problem too. A search keeps swapping the two products that help most, until no swap helps. [`banner/build.py`](banner/build.py) then costs all 3,628,800 layouts and asks a second solver, CP-SAT, for its own proof. I picked an instance where the search ends at the optimum. On most of the instances tried, it stops short.

## Publications

- 2026. *The Mergeable Storage Location Assignment Problem: A Flow-Based Decomposition with Energy and Carbon Accounting.* CIE53, Abu Dhabi. Best Graduate Student Paper Award. [Abstract](https://www.cie2026.science/sections/I17/220)
- 2026. *Storage Location Assignment with Mergeable Locations.* ROADEF, Tours. [HAL](https://hal.science/hal-05534864)
- 2025. *Optimizing Automated Warehouse Operations: A Novel Approach to the Correlated Storage Location Assignment Problem (CSLAP).* IEEE SoSE, Tirana. [IEEE](https://ieeexplore.ieee.org/document/11083830), [HAL](https://hal.science/hal-05464805)
- 2025. *Novel Approach to the Correlated Storage Location Assignment Problem (CSLAP) in Automated Warehouse Environments.* ROADEF, Champs-sur-Marne. [HAL](https://hal.science/hal-05464820)
- 2024. *Strategic Solutions for Warehouse Optimization: Tackling the Storage Location Assignment Problem.* ROADEF, Amiens. [HAL](https://hal.science/hal-04747824)
- 2023. *Optimizing Warehouse Storage: The Location Assignment Problem.* ICITEE, Tirana. [HAL](https://hal.science/hal-04333396)

I am first author on all six, with Marwane Bouznif, Dritan Nace and Antoine Jouglet.

## Tools and contact

Python, SQL and C++. Gurobi, CPLEX, Hexaly, HiGHS, OR-Tools and Pyomo.

[LinkedIn](https://www.linkedin.com/in/ermal-belul). I work in English and French.
