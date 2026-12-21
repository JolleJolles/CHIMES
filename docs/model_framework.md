# A modular framework for comparing collective movement models

Working draft for discussion with the CHIMES collaborators and development of the Methods in Ecology and Evolution manuscript.

## Scientific rationale

Collective movement models differ in assumptions about how animals perceive their surroundings, select interaction partners, respond to those partners and translate these responses into movement. Many models generate similar macroscopic patterns despite different individual-level mechanisms. Comparisons among complete models therefore confound several mechanistic differences.

CHIMES aims to provide published reference models in a common simulation and experimental framework. A complementary goal is to enable controlled changes to individual model assumptions while holding other assumptions, initial conditions and experimental designs constant. This enables researchers to investigate which mechanisms are necessary or sufficient for a particular collective pattern and whether ecological predictions are robust across alternative formulations.

## Components of an individual movement update

| Component | Question | Example alternatives |
|---|---|---|
| Detection | What information is available to the individual? | Omnidirectional, limited field of view, visual occlusion, sensory range |
| Neighbour selection | Which available individuals contribute to a response? | Metric radius, nearest k individuals, Voronoi adjacency |
| Interaction sampling | Which eligible neighbours are actually sampled during an update? | All eligible neighbours, stochastic weighted pair selection |
| Update timing | When are decisions and movement updated? | Synchronous decisions, asynchronous decisions, separate integration intervals |
| Response | How does an individual respond to each neighbour? | Avoidance, orientation matching, attraction, velocity matching |
| Response weighting | How strongly does each neighbour contribute? | Uniform, distance-dependent, angular-dependent, velocity-dependent |
| Response integration | How are multiple responses combined? | Repulsion priority, weighted sum of directions, additive forces |
| Movement dynamics | How does the resulting response change movement? | Constant speed and heading updates, velocity updates, coupled speed and angular dynamics |
| External influences | What other information modifies movement? | Goals, predators, structures, environmental gradients |
| Individual variation | How does the mechanism differ among individuals? | Discrete types, continuous trait distributions |

These components are conceptually independent but their mathematical representations need to be compatible. For example, a directional response vector cannot automatically serve as a physical acceleration without defining its units and magnitude. A hybrid that adds speed dynamics to Vicsek requires an explicit longitudinal acceleration rule, parameterisation and integration method.

### Neighbour selection and detection

Metric neighbourhoods select individuals within a distance threshold. Fixed-number topological neighbourhoods select the nearest k eligible individuals. Voronoi neighbourhoods identify agents with adjacent Voronoi cells, yielding a variable number of neighbours. Visual detection may depend on angular extent, field of view and intervening bodies or structures. Detection can be combined with any neighbour selection mechanism.

A topological filter applied within a finite metric zone differs from strictly metric-free interaction. CHIMES currently exposes the former in Full mode, including optional Voronoi and nearest-neighbour filtering. Visual selection is now available in compatible Full-mode models. Completely metric-free Voronoi alignment is implemented in Ginelli & Chaté (2010), and metric-free Voronoi force interactions in Klamser (2021). Full-mode Vicsek also supports unrestricted Voronoi and nearest-neighbour selection. Visual selection uses visible angular width in the planar body-occlusion calculation; a separate visual range cap can still limit detection.

### Empirical comparison of interaction neighbourhoods

Strandburg-Peshkin et al. (2013) provides a direct empirical precedent for comparing four neighbourhood definitions. The study reconstructed time-varying networks from tracked golden shiners during experimentally induced leadership events. A common probabilistic response model was fitted to observed responses under each neighbourhood assumption. Fish trajectories were measured experimentally; the comparison concerned information propagation conditional on those trajectories rather than forward simulation of collective movement.

The authors cite Couzin et al. (2005) for metric interaction ranges, Ballerini et al. (2008) for fixed-number topological neighbourhoods, and Ginelli & Chaté (2010) for Voronoi neighbourhoods. Their visual neighbourhood is defined using the visible angular extent of other fish, accounting for occlusion and a minimum detection threshold. Lemasson et al. (2013) is also cited in their discussion of sensory mediation.

For their leadership experiments, the visual neighbourhood received the greatest empirical support, followed by Voronoi. Their network comparison also illustrates how neighbour selection changes information redundancy. CHIMES could extend this line of investigation by testing how these neighbourhood assumptions affect movement trajectories and emergent collective behaviour when the remaining movement rules are held constant. The results of the original experiments concern information propagation in golden shiners.

### Response weighting and integration

Couzin 2002 sums unit vectors over zone members. Once a neighbour is in a zone, its distance does not alter its contribution to that sum. Overlapping zones allow one neighbour to contribute to multiple responses. Hemelrijk and Hildenbrandt 2008 uses inverse-distance weighting for separation, mean heading for alignment and unit displacement vectors for cohesion; each resulting steering vector is normalised and scaled by a response weight. Klamser 2021 instead uses a signed continuous distance force and relative velocities, with longitudinal and transverse projections governing speed and turning. Boids uses distance-sensitive separation and local velocity and position averages.

Distinguish weighting of individual neighbours from weighting entire response components. Repulsion priority is one integration policy; simultaneous additive responses are another. Changing these independently would allow direct comparisons of the role of avoidance precedence and response strength.

### Interaction sampling and update timing

Bode, Franks & Wood (2011) demonstrate how effective topological interaction can emerge from stochastic weighted sampling of interaction partners within a metric range, rather than a fixed neighbour count. Distinguish the eligible neighbourhood from the set of partners actually sampled at each decision event. Random partner sampling can itself lead to movement variability.

Papadopoulou et al. (2022), HoPE, uses asynchronous information updates with a shared decision interval, distinct from the numerical integration interval. This allows agents to retain responses between decisions while their position and velocity continue to evolve. The current CHIMES engine updates decisions synchronously from one shared snapshot. Asynchronous decision scheduling and stochastic partner sampling are future extensions, potentially informed by these published models.

### Predator–prey models

Current CHIMES directed relationships provide generic pursuit, avoidance and capture. Published predator–prey models should be considered as additional reference implementations. HoPE is a particularly relevant example, with explicit predator-heading avoidance, pursuit strategies, and response-specific neighbourhoods. Other collective escape and disturbance models could be compared under standard experimental conditions. Ballerini 2008 includes the published external predator turning perturbation, and a complete predator trajectory and obstacle experiment remain separate validation scenarios.

## Comparative matrix of model mechanisms

Draft table for the manuscript. A tick (✓) indicates an active mechanism in the reference formulation represented by CHIMES Core mode; — indicates absence. The table covers the original dimensionality of the referenced formulation and uses the planar CHIMES adaptation for other entries. The original Reynolds model is additionally distinguished from the simplified Boids implementation. Full-mode extensions are excluded. Grégoire et al. (2003) is a candidate for future implementation.

### A. Interaction neighbourhood and geometry

| Model | Original dimension | CHIMES dimension | Metric | Fixed-number | Voronoi | Visual occlusion | Adaptive radius |
|---|---|---|---|---|---|---|---|
| Reynolds-inspired Boids (1987) | 3D | 2D | ✓ | — | — | — | — |
| Vicsek et al. (1995) | 2D | 2D | ✓ | — | — | — | — |
| Couzin et al. (2002) | 3D | 2D | ✓ | — | — | — | — |
| Couzin et al. (2005) | 2D | 2D | ✓ | — | — | — | — |
| Hemelrijk & Hildenbrandt (2008) | 3D | 2D | ✓ | — | — | — | ✓ |
| Ballerini et al. (2008) | 2D | 2D | ✓ | ✓ | — | — | — |
| Ginelli & Chaté (2010) | 2D | 2D | — | — | ✓ | — | — |
| Klamser et al. (2021) | 2D | 2D | — | — | ✓ | — | — |
| Grégoire et al. (2003), candidate | 2D/3D | Planned 2D | ✓ | — | ✓ | — | — |

Ballerini compares alternative metric and fixed-number neighbourhoods, and supplementary experiments include distance or rank weighting. The metric and Voronoi ticks for Grégoire indicate a conjunction: individuals must satisfy both conditions. Hemelrijk uses a density-dependent perception radius and response-specific blind angles. Visual occlusion refers to explicit masking by intervening bodies. A field-of-view restriction alone does not establish visual occlusion.

### B. Social responses and weighting

| Model | Avoidance | Alignment | Attraction | Uniform neighbour contributions* | Distance-dependent contributions* | Relative velocity | Directional information |
|---|---|---|---|---|---|---|---|
| Reynolds-inspired Boids | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | — |
| Vicsek 1995 | — | ✓ | — | ✓ | — | — | — |
| Couzin 2002 | ✓ | ✓ | ✓ | ✓ | — | — | — |
| Couzin 2005 | ✓ | ✓ | ✓ | ✓ | — | — | ✓ |
| Hemelrijk & Hildenbrandt 2008 | ✓ | ✓ | ✓ | ✓ | ✓ | — | — |
| Ballerini 2008 | — | ✓ | — | ✓ | ✓ | — | — |
| Ginelli & Chaté 2010 | — | ✓ | — | ✓ | — | — | — |
| Klamser 2021 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | — |
| Grégoire 2003, candidate | ✓ | ✓ | ✓ | ✓ | ✓ | — | — |

*Uniform and distance-dependent contributions may coexist across different responses. Uniform denotes equal coefficients on neighbour headings or unit displacement vectors within at least one response. Distance-dependent denotes a response magnitude or weighting varying with distance within an eligible neighbourhood. Metric zone membership itself does not count as distance weighting. Relative velocity means velocity differences or velocity matching, including speed differences. Directional information denotes the explicitly informed preferred-direction term.

### C. Response integration and movement dynamics

| Model | Repulsion priority | Simultaneous social responses | Heading update | Velocity increment | Coupled speed/heading equations | Variable speed | Speed recovery |
|---|---|---|---|---|---|---|---|
| Reynolds-inspired Boids | — | ✓ | — | ✓ | — | ✓ | — |
| Vicsek 1995 | — | — | ✓ | — | — | — | — |
| Couzin 2002 | ✓ | ✓ | ✓ | — | — | — | — |
| Couzin 2005 | ✓ | ✓ | ✓ | — | — | — | — |
| Hemelrijk & Hildenbrandt 2008 | — | ✓ | — | ✓ | — | ✓ | ✓ |
| Ballerini 2008 | — | — | ✓ | — | — | — | — |
| Ginelli & Chaté 2010 | — | — | ✓ | — | — | — | — |
| Klamser 2021 | — | ✓ | — | — | ✓ | ✓ | ✓ |
| Grégoire 2003, candidate | — | ✓ | ✓ | — | — | — | — |

Couzin adds alignment and attraction when avoidance is inactive, hence both integration columns are ticked. The original Reynolds (1987) formulation uses prioritised acceleration allocation and speed damping; the CHIMES Boids variant uses additive steering and speed limits. Variable speed refers to temporal changes in an individual's own speed, distinct from fixed speed differences among individuals. These are working classifications to verify against the papers and implementation before submission.

### Distinguishing directional and force-based models

A model's interaction neighbourhood specifies which individuals contribute. Its social response specifies what they contribute. The movement dynamics then determine the physical or kinematic meaning of the resulting vector.

1. **Heading-based models.** A desired direction vector d is constructed from social responses. Its direction sets a new heading, possibly with noise or a turning limit. Speed is prescribed independently. A large resultant vector has the same effect as a small vector with identical orientation, unless the model introduces an explicit magnitude-dependent turning rule. Vicsek, Ginelli and the Couzin models follow this approach.

2. **Velocity-increment or acceleration-based models.** A weighted sum of steering vectors determines an increment to velocity. In physical units, v(t+dt) = v(t) + F(t) dt / m, where F is an effective force and m is mass. Both magnitude and direction can matter. Hemelrijk & Hildenbrandt combines social steering and speed recovery with an acceleration cap. The simplified CHIMES Boids model uses a discrete velocity increment with speed limits.

3. **Coupled speed and angular dynamics.** Klamser resolves the social force into longitudinal and transverse components. The longitudinal projection changes scalar speed, while the transverse projection changes heading at a rate that depends on the current speed and turning friction. This explicitly represents speed-dependent manoeuvrability.

The term “force-based” can therefore refer to a force-like interaction function or to a dynamical equation that integrates acceleration. Grégoire's model illustrates the distinction: it includes a distance-dependent body force in its direction calculation, yet retains prescribed speed. A force-like attraction–repulsion law can be combined with a heading-based model, provided the conversion from response to heading is stated. For manuscript clarity, classify the response function and the movement update separately.

### Reference models and controlled extensions

Core mode defines the reference assumptions of a published model, with the planar and numerical adaptations documented separately. Full mode exposes compatible extensions. Each configuration must record the selected model, the actual active mechanisms and their parameters. Changing an assumption produces an explicitly identifiable hybrid formulation.

Initial implementation: Couzin 2002 supports an adjustable inner attraction radius in Full mode, and compatible models support metric, Voronoi and fixed-number neighbour selection. Published force-based and heading-based models retain their own update equations. A general selector for response weighting and integration, a fully metric-free option for zonal models and interchangeable velocity dynamics remain development goals.

Examples for future comparative analyses:

- Hold Couzin 2002 movement rules and parameters fixed and compare metric neighbourhoods with Voronoi-filtered neighbourhoods.
- Hold zone geometry fixed and vary the degree of overlap of alignment and attraction.
- Compare fixed-speed Vicsek with a clearly specified variable-speed extension using the same alignment rule.
- Examine how these assumptions affect group cohesion, polarisation, fission–fusion, spatial sorting and individual influence.
- Evaluate whether ecological predictions concerning disturbance, leadership or environmental heterogeneity generalise across models.

For reproducible comparisons, standardise initial positions, population size, arena, time units, observation intervals and randomisation protocols wherever appropriate. Document differences in physical parameter units, calibration and numerical time stepping. Validate reference implementations against published results before using them to draw mechanistic conclusions.

## References

- Reynolds (1987), [Flocks, herds, and schools](https://doi.org/10.1145/37401.37406).
- Vicsek et al. (1995), [Novel type of phase transition in a system of self-driven particles](https://doi.org/10.1103/PhysRevLett.75.1226).

- Couzin et al. (2002), [Collective memory and spatial sorting in animal groups](https://doi.org/10.1006/jtbi.2002.3065).
- Hemelrijk & Hildenbrandt (2008), [Self-organized shape and frontal density of fish schools](https://doi.org/10.1111/j.1439-0310.2007.01459.x).
- Kolpas et al. (2013), [How the spatial position of individuals affects their influence on swarms](https://doi.org/10.1371/journal.pone.0058525).
- Klamser et al. (2021), [Impact of variable speed on collective movement of animal groups](https://doi.org/10.3389/fphy.2021.715996).

- Couzin et al. (2005), [Effective leadership and decision-making in animal groups on the move](https://doi.org/10.1038/nature03236).
- Ballerini et al. (2008), [Interaction ruling animal collective behavior depends on topological rather than metric distance](https://doi.org/10.1073/pnas.0711437105).
- Ginelli & Chaté (2010), [Relevance of metric-free interactions in flocking phenomena](https://doi.org/10.1103/PhysRevLett.105.168103).
- Grégoire, Chaté & Tu (2003), [Moving and staying together without a leader](https://doi.org/10.1016/S0167-2789(03)00102-7).
- Strandburg-Peshkin et al. (2013), [Visual sensory networks and effective information transfer in animal groups](https://doi.org/10.1016/j.cub.2013.07.059).
- Lemasson et al. (2013), [Motion-guided attention promotes adaptive communications during social navigation](https://doi.org/10.1098/rspb.2012.2003).

## Candidate model: Grégoire et al. (2003)

This model retains constant-speed motion and uses a weighted heading update combining alignment and pairwise attraction–repulsion. Its piecewise distance force includes a hard repulsion core, an equilibrium separation, a linear intermediate response, and a longer-distance attraction region. Neighbours meet both a metric cutoff and first-shell Voronoi adjacency. The model is particularly relevant to transitions between dispersed, liquid-like and solid-like collective states. This combination differs from Couzin's priority-based directional zones and Klamser's continuous speed dynamics. It is a candidate for later implementation.

- Bode et al. (2011), [Limited interactions in flocks](https://pmc.ncbi.nlm.nih.gov/articles/PMC3033030/).
- Papadopoulou et al. (2022), [Self-organization of collective escape in pigeon flocks](https://doi.org/10.1371/journal.pcbi.1009772).
