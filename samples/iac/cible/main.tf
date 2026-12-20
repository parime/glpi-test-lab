# Cible d'analyse fictive : volontairement mal configurée pour produire des constats.
# Jamais déployée (aucun fournisseur configuré, aucun identifiant).

resource "aws_s3_bucket" "archives_rh" {
  bucket = "archives-rh.example"
}

resource "aws_s3_bucket_public_access_block" "archives_rh" {
  bucket                  = aws_s3_bucket.archives_rh.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = false
  restrict_public_buckets = false
}

resource "aws_security_group" "administration" {
  name        = "administration"
  description = "Acces d'administration du portail"

  ingress {
    description = "SSH depuis partout"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_db_instance" "portail" {
  identifier          = "portail"
  engine              = "mariadb"
  instance_class      = "db.t3.micro"
  allocated_storage   = 20
  storage_encrypted   = false
  publicly_accessible = true
  skip_final_snapshot = true
}
