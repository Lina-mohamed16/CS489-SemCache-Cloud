# Package validation

- Application source and deploy/app.zip match the supplied appcloud.zip byte for byte.
- CloudFormation template and inference load-test script match the supplied originals.
- Python source syntax checked.
- Cache-logic unit tests (test doubles, no live inference): passed.
- No AWS resources were changed or accessed during packaging. No live deployment or model inference was rerun.
