#!/bin/bash
# Replaces K3s by an upstream kubeadm cluster (same Kubernetes minor, containerd from Ubuntu, flannel CNI,
# kube-proxy in iptables mode) on the two lab VMs. Runs on the Proxmox host. The join token is never printed.
set -u
CP=192.0.2.11; W1=192.0.2.12; KV=${KV:-1.37}; L=/opt/k8s-tested-lab
S="ssh -n -o BatchMode=yes"
prep='set -e
sudo /usr/local/bin/k3s-uninstall.sh >/dev/null 2>&1 || true
sudo /usr/local/bin/k3s-agent-uninstall.sh >/dev/null 2>&1 || true
sudo swapoff -a; sudo sed -i "/ swap / s/^/#/" /etc/fstab
printf "overlay\nbr_netfilter\n" | sudo tee /etc/modules-load.d/k8s.conf >/dev/null; sudo modprobe overlay; sudo modprobe br_netfilter
printf "net.bridge.bridge-nf-call-iptables=1\nnet.bridge.bridge-nf-call-ip6tables=1\nnet.ipv4.ip_forward=1\n" | sudo tee /etc/sysctl.d/k8s.conf >/dev/null; sudo sysctl --system >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq containerd apt-transport-https ca-certificates curl gpg conntrack >/dev/null
sudo mkdir -p /etc/containerd; containerd config default | sed "s/SystemdCgroup = false/SystemdCgroup = true/" | sudo tee /etc/containerd/config.toml >/dev/null
sudo systemctl restart containerd
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/vKV/deb/Release.key | sudo gpg --dearmor --yes -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/vKV/deb/ /" | sudo tee /etc/apt/sources.list.d/kubernetes.list >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq kubelet kubeadm kubectl >/dev/null
sudo apt-mark hold kubelet kubeadm kubectl >/dev/null
sudo systemctl enable --now kubelet >/dev/null 2>&1
echo "prep ok $(hostname) $(kubeadm version -o short) containerd $(containerd --version | cut -d" " -f3)"'
prep=${prep//vKV/v$KV}
for ip in $CP $W1; do $S labuser@$ip "$prep" & done; wait
$S labuser@$CP 'sudo kubeadm init --pod-network-cidr=10.244.0.0/16 --node-name node-cp > /tmp/kinit.log 2>&1; echo init rc=$?; mkdir -p ~/.kube; sudo cp /etc/kubernetes/admin.conf ~/.kube/config; sudo chown $(id -u):$(id -g) ~/.kube/config
kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml >/dev/null && echo flannel ok
kubectl taint nodes node-cp node-role.kubernetes.io/control-plane:NoSchedule- >/dev/null && echo untainted'
JOIN=$($S labuser@$CP 'sudo kubeadm token create --print-join-command 2>/dev/null')
$S labuser@$W1 "sudo $JOIN --node-name node-w1 > /tmp/kjoin.log 2>&1; echo join rc=\$?"
unset JOIN
$S labuser@$CP 'cat ~/.kube/config' > $L/kubeconfig; chmod 600 $L/kubeconfig
sleep 40
$L/bin/kubectl --kubeconfig $L/kubeconfig get nodes -o wide
for ip in $CP $W1; do $S labuser@$ip 'sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock pull registry.k8s.io/e2e-test-images/agnhost:2.56 >/dev/null && echo pulled'; done
