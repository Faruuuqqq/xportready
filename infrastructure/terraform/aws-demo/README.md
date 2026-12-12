# Disposable AWS demo infrastructure

This Terraform module is intentionally disabled by default. It describes a single Amazon Linux EC2 instance, encrypted 30 GiB root volume, VPC, outbound connectivity and SSM instance role. There are **no inbound security group rules**, no SSH key, no public ingress, no production database or managed Kubernetes. The instance has a public IPv4 address for outbound internet and SSM connectivity; its address is not an application endpoint.

Validation without provisioning:
```sh
terraform init -backend=false
terraform fmt -check
terraform validate
```

Only a user with authorized AWS credentials and reviewed billing constraints should consider provisioning. EC2, EBS, public IPv4 and network usage may incur charges. The module does not install or launch the application. Use a dedicated sandbox AWS account/region. Do not use sensitive or real customer data.

To inspect a real plan (no infrastructure creation):
```sh
terraform init
terraform plan -var=enable_demo=true -out=demo.tfplan
```

Review every resource, regional prices, permissions and state handling before applying. Applying is a separate deliberate decision; no cloud resources have been created by this project.

After an authorized apply, verify SSM managed-instance registration. Install Docker and the Compose plugin through the normal trusted package channels and run the local Compose profile with all ports bound to loopback. Use the SSM Session Manager plugin from your workstation:
```sh
aws ssm start-session --target "$(terraform output -raw instance_id)" --document-name AWS-StartPortForwardingSession --parameters '{"portNumber":["3000"],"localPortNumber":["3000"]}'
```

Access the demo through localhost:3000. Local HTTP cookie mode is only for this isolated tunnel; a public deployment requires TLS, proper identity, network isolation, backups, and reviewed secrets. Keep credentials out of Terraform variables and source control. State can contain infrastructure metadata; use secure storage and review access.

For an intentionally disposable environment, after exporting any data you need, review the destroy plan and destroy the resources:
```sh
terraform plan -destroy -var=enable_demo=true
terraform destroy -var=enable_demo=true
```

Do not assume stopping the instance eliminates all charges. Verify the account's billing/resource inventory afterward.
