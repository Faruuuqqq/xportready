data "aws_ssm_parameter" "ami" {
  count = var.enable_demo ? 1 : 0
  name  = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_vpc" "demo" {
  count                = var.enable_demo ? 1 : 0
  cidr_block           = "10.42.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "xportready-demo" }
}

resource "aws_subnet" "demo" {
  count                   = var.enable_demo ? 1 : 0
  vpc_id                  = aws_vpc.demo[0].id
  cidr_block              = "10.42.1.0/24"
  map_public_ip_on_launch = true
}

resource "aws_internet_gateway" "demo" {
  count  = var.enable_demo ? 1 : 0
  vpc_id = aws_vpc.demo[0].id
}

resource "aws_route_table" "demo" {
  count  = var.enable_demo ? 1 : 0
  vpc_id = aws_vpc.demo[0].id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.demo[0].id
  }
}

resource "aws_route_table_association" "demo" {
  count          = var.enable_demo ? 1 : 0
  subnet_id      = aws_subnet.demo[0].id
  route_table_id = aws_route_table.demo[0].id
}

resource "aws_security_group" "demo" {
  count       = var.enable_demo ? 1 : 0
  name_prefix = "xportready-demo-"
  description = "No inbound ports; outbound HTTPS and registry access via internet"
  vpc_id      = aws_vpc.demo[0].id
  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_iam_role" "ssm" {
  count       = var.enable_demo ? 1 : 0
  name_prefix = "xportready-demo-"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  count      = var.enable_demo ? 1 : 0
  role       = aws_iam_role.ssm[0].name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "ssm" {
  count       = var.enable_demo ? 1 : 0
  name_prefix = "xportready-demo-"
  role        = aws_iam_role.ssm[0].name
}

resource "aws_instance" "demo" {
  count                       = var.enable_demo ? 1 : 0
  ami                         = data.aws_ssm_parameter.ami[0].value
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.demo[0].id
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.demo[0].id]
  iam_instance_profile        = aws_iam_instance_profile.ssm[0].name
  monitoring                  = false
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    encrypted             = true
    volume_type           = "gp3"
    volume_size           = 30
    delete_on_termination = true
  }
  tags       = { Name = "xportready-demo" }
  depends_on = [aws_route_table_association.demo, aws_iam_role_policy_attachment.ssm]
}
