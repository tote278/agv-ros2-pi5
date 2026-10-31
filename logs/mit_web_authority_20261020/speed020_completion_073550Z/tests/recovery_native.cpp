// Real BT.CPP/ Nav2 control plugins, fake leaf actions only. NO ROS node/commands.
#include <behaviortree_cpp/bt_factory.h>
#include <iostream>
#include <stdexcept>
using namespace BT;
int main(int argc,char**argv){
 for(int mode=0;mode<3;++mode){
  BehaviorTreeFactory f;
  for(auto name:{"recovery_node","pipeline_sequence","rate_controller"}) f.registerFromPlugin(std::string("/opt/ros/jazzy/lib/libnav2_")+name+"_bt_node.so");
  int compute=0,waits=0;
  auto selector=[&](const std::string&name,const std::string&kind){f.registerSimpleAction(name,[kind](TreeNode&n){n.setOutput("selected_"+kind,std::string("MOCK"));return NodeStatus::SUCCESS;},{OutputPort<std::string>("selected_"+kind),InputPort<std::string>("default_"+kind),InputPort<std::string>("topic_name")});};
  selector("ControllerSelector","controller");selector("PlannerSelector","planner");
  f.registerSimpleAction("ComputePathToPose",[&](TreeNode&n){++compute;n.setOutput("error_code_id",1);n.setOutput("path",std::string("MOCK_PATH"));return (mode==0||compute>1&&mode==1)?NodeStatus::SUCCESS:NodeStatus::FAILURE;},{InputPort<std::string>("goal"),OutputPort<std::string>("path"),InputPort<std::string>("planner_id"),OutputPort<int>("error_code_id")});
  f.registerSimpleAction("FollowPath",[](TreeNode&n){n.setOutput("error_code_id",0);return NodeStatus::SUCCESS;},{InputPort<std::string>("path"),InputPort<std::string>("controller_id"),OutputPort<int>("error_code_id")});
  for(auto name:{"WouldAControllerRecoveryHelp","WouldAPlannerRecoveryHelp"})f.registerSimpleCondition(name,[](TreeNode&){return NodeStatus::SUCCESS;},{InputPort<int>("error_code")});
  f.registerSimpleAction("Wait",[&](TreeNode&){++waits;return NodeStatus::SUCCESS;},{InputPort<double>("wait_duration")});
  auto bb=Blackboard::create();bb->set("goal",std::string("MOCK_GOAL"));bb->set("follow_path_error_code",0);auto tree=f.createTreeFromFile(argv[1],bb);
  NodeStatus status=NodeStatus::IDLE;
  for(int tick=0;tick<30 && status!=NodeStatus::SUCCESS && status!=NodeStatus::FAILURE;++tick)status=tree.tickOnce();
  if(mode==0 && !(status==NodeStatus::SUCCESS && waits==0))throw std::runtime_error("unexpected recovery on success");
  if(mode==1 && !(status==NodeStatus::SUCCESS && waits==1 && compute==2))throw std::runtime_error("one failure/retry did not recover");
  if(mode==2 && !(status==NodeStatus::FAILURE && waits==1 && compute==2))throw std::runtime_error("retry not bounded");
  std::cout<<"mode="<<mode<<" status="<<toStr(status)<<" attempts="<<compute<<" waits="<<waits<<" PASS\n";
 }
}
