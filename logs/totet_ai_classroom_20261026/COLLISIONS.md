# Classroom frozen test — every collision

Tall static geometry intersects lidar plane; individual rays can miss thin legs or be occluded.
| Policy | Seed | Object | Input rays consistent | v / w | Near Goal |
|---|---|---|---|---|---|
|best330k|28002|boundary|18|0.044/-0.300|False|
|best330k|28008|boundary|18|0.100/-0.300|True|
|best330k|28009|boundary|18|0.100/-0.186|True|
|best330k|28012|boundary|16|0.100/-0.293|True|
|best330k|28023|boundary|19|0.097/-0.132|True|
|best330k|28025|boundary|18|0.100/-0.013|False|
|best330k|28031|boundary|18|0.097/0.300|True|
|best330k|28035|boundary|17|0.100/0.295|True|
|best330k|28040|boundary|18|0.097/0.000|True|
|best330k|28041|boundary|17|0.100/0.292|True|
|best330k|28046|boundary|18|0.100/-0.300|True|

Range agreement within3cm is supporting evidence, not semantic detection. Zero agreeing rays is insufficient-observation at final input; not proof object never visible earlier. No outside-height/dynamic objects in this benchmark.
## best330k 28002
![trajectory](benchmark_v1/trajectories/best330k_28002.png)
## best330k 28008
![trajectory](benchmark_v1/trajectories/best330k_28008.png)
## best330k 28009
![trajectory](benchmark_v1/trajectories/best330k_28009.png)
## best330k 28012
![trajectory](benchmark_v1/trajectories/best330k_28012.png)
## best330k 28023
![trajectory](benchmark_v1/trajectories/best330k_28023.png)
## best330k 28025
![trajectory](benchmark_v1/trajectories/best330k_28025.png)
## best330k 28031
![trajectory](benchmark_v1/trajectories/best330k_28031.png)
## best330k 28035
![trajectory](benchmark_v1/trajectories/best330k_28035.png)
## best330k 28040
![trajectory](benchmark_v1/trajectories/best330k_28040.png)
## best330k 28041
![trajectory](benchmark_v1/trajectories/best330k_28041.png)
## best330k 28046
![trajectory](benchmark_v1/trajectories/best330k_28046.png)