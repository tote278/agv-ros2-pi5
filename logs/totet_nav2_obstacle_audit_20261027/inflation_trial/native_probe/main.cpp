// Memory-only use of installed Nav2 libraries. No rclcpp::init, Node, DDS,
// publisher, subscriber, service, action client, executor, or hardware access.
#include <fstream>
#include <iostream>
#include <vector>
#include <string>
#include <cmath>
#include <algorithm>
#include <cstring>
#include "nav2_costmap_2d/inflation_layer.hpp"
#include "nav2_navfn_planner/navfn.hpp"
#include "dwb_critics/base_obstacle.hpp"
#include "dwb_critics/obstacle_footprint.hpp"
#include "dwb_core/exceptions.hpp"
struct Inflation:nav2_costmap_2d::InflationLayer {
 void setup(nav2_costmap_2d::LayeredCostmap* cm,double r,double scale,double inscribed){
  layered_costmap_=cm;inflation_radius_=r;cost_scaling_factor_=scale;inscribed_radius_=inscribed;
  inflate_unknown_=false;inflate_around_unknown_=false;enabled_=true;need_reinflation_=false;matchSize();
 }
 unsigned int radiusCells(){return cell_inflation_radius_;}
};
struct Base:dwb_critics::BaseObstacleCritic{
 explicit Base(nav2_costmap_2d::Costmap2D*c){costmap_=c;name_="BaseObstacle";sum_scores_=false;}
};
struct Full:dwb_critics::ObstacleFootprintCritic{
 explicit Full(nav2_costmap_2d::Costmap2D*c){costmap_=c;name_="ObstacleFootprint";}
};
int main(int argc,char**argv){
 if(argc<10)return 2;
 unsigned int w=std::stoul(argv[1]),h=std::stoul(argv[2]);double res=std::stod(argv[3]);
 double radius=std::stod(argv[4]),scale=std::stod(argv[5]),inscribed=std::stod(argv[6]);
 nav2_costmap_2d::LayeredCostmap layered("map",false,true);layered.resizeMap(w,h,res,0,0);
 auto cm=layered.getCostmap();std::ifstream input(argv[7],std::ios::binary);input.read((char*)cm->getCharMap(),w*h);if(!input)return 3;
 Inflation inf;inf.setup(&layered,radius,scale,inscribed);inf.updateCosts(*cm,0,0,w,h);
 std::ofstream out(argv[8],std::ios::binary);out.write((char*)cm->getCharMap(),w*h);out.close();
 std::ifstream pairs(argv[9]);int sx,sy,gx,gy,id=0;
 std::cout<<"{\"radius_cells\":"<<inf.radiusCells()<<",\"paths\":[";
 while(pairs>>sx>>sy>>gx>>gy){
  auto costs=std::vector<unsigned char>(cm->getCharMap(),cm->getCharMap()+w*h);
  costs[sy*w+sx]=0;nav2_navfn_planner::NavFn nav(w,h);nav.setCostmap(costs.data(),true,true);
  // NavfnPlanner production reverses potential start/goal, then extracts robot -> goal.
  int start[]={gx,gy},goal[]={sx,sy};nav.setStart(start);nav.setGoal(goal);
  bool found=nav.calcNavFnDijkstra([](){return false;},true);
  int n=nav.calcPath(4*std::max(w,h));if(id++)std::cout<<",";
  std::cout<<"{\"found\":"<<(found&&n>0?"true":"false")<<",\"points\":[";
  for(int i=n-1;i>=0;i--){if(i!=n-1)std::cout<<",";std::cout<<"["<<nav.getPathX()[i]<<","<<nav.getPathY()[i]<<"]";}
  std::cout<<"]}";
 }
 std::cout<<"],\"critic_poses\":[";
 // Optional explicit poses are in grid-local metres and radians.
 Base base(cm);Full full(cm);std::ifstream poses(argc>10?argv[10]:"/dev/null");double x,y,a;int j=0;
 while(poses>>x>>y>>a){
  geometry_msgs::msg::Pose2D pose;pose.x=x;pose.y=y;pose.theta=a;
  dwb_critics::Footprint footprint;
  for(auto xy:{std::pair<double,double>{.09,.15},{.09,-.15},{-.09,-.15},{-.09,.15}}){
   geometry_msgs::msg::Point p;p.x=x+xy.first*std::cos(a)-xy.second*std::sin(a);p.y=y+xy.first*std::sin(a)+xy.second*std::cos(a);footprint.push_back(p);
  }
  bool br=false,fr=false;double score=-1;
  try{score=base.scorePose(pose);}catch(const dwb_core::IllegalTrajectoryException&){br=true;}
  try{full.scorePose(pose,footprint);}catch(const dwb_core::IllegalTrajectoryException&){fr=true;}
  if(j++)std::cout<<",";
  std::cout<<"{\"base_rejected\":"<<(br?"true":"false")<<",\"base_cost\":"<<score<<",\"footprint_rejected\":"<<(fr?"true":"false")<<"}";
 }
 std::cout<<"]}"<<std::endl;
 return 0;
}
