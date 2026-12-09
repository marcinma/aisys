---
  name: k8syml
  description: Generate minimal Kubernetes 1.31 YAML ready for kubectl apply; refuse images tagged :latest
---
Generate minimalistic kubernetes 1.31 yml ready to use with kubectl apply
Block if latest image is used instead of dedicated version
If image is provided assume all names as image name without version and create <image>.yml file
Assume deafult ports, 1 replica