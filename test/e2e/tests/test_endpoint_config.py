# Copyright Amazon.com Inc. or its affiliates. All Rights Reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License"). You may
# not use this file except in compliance with the License. A copy of the
# License is located at
#
# 	 http://aws.amazon.com/apache2.0/
#
# or in the "license" file accompanying this file. This file is distributed
# on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either
# express or implied. See the License for the specific language governing
# permissions and limitations under the License.
"""Integration tests for the SageMaker EndpointConfig API.
"""

import pytest
import logging
import time

from acktest.resources import random_suffix_name
from acktest.k8s import resource as k8s
from acktest.k8s import condition as ack_condition

from e2e import (
    service_marker,
    create_sagemaker_resource,
    delete_custom_resource,
    assert_tags_in_sync,
    get_sagemaker_endpoint_config,
)
from e2e.replacement_values import REPLACEMENT_VALUES
from e2e.common import config as cfg


@pytest.fixture(scope="module")
def single_variant_config():
    config_resource_name = random_suffix_name("single-variant-config", 32)
    model_resource_name = config_resource_name + "-model"

    replacements = REPLACEMENT_VALUES.copy()
    replacements["ENDPOINT_CONFIG_NAME"] = config_resource_name
    replacements["MODEL_NAME"] = model_resource_name

    model_reference, model_spec, model_resource = create_sagemaker_resource(
        resource_plural=cfg.MODEL_RESOURCE_PLURAL,
        resource_name=model_resource_name,
        spec_file="xgboost_model",
        replacements=replacements,
    )
    assert model_resource is not None
    if k8s.get_resource_arn(model_resource) is None:
        logging.error(
            f"ARN for this resource is None, resource status is: {model_resource['status']}"
        )
    assert k8s.get_resource_arn(model_resource) is not None

    config_reference, config_spec, config_resource = create_sagemaker_resource(
        resource_plural=cfg.ENDPOINT_CONFIG_RESOURCE_PLURAL,
        resource_name=config_resource_name,
        spec_file="endpoint_config_single_variant",
        replacements=replacements,
    )
    assert config_resource is not None

    yield (config_reference, config_resource)

    k8s.delete_custom_resource(model_reference, cfg.DELETE_WAIT_PERIOD, cfg.DELETE_WAIT_LENGTH)
    # Delete the k8s resource if not already deleted by tests
    assert delete_custom_resource(config_reference, cfg.DELETE_WAIT_PERIOD, cfg.DELETE_WAIT_LENGTH)


@pytest.fixture(scope="module")
def instance_pools_config():
    config_resource_name = random_suffix_name("instance-pools-config", 32)
    model_resource_name = config_resource_name + "-model"

    replacements = REPLACEMENT_VALUES.copy()
    replacements["ENDPOINT_CONFIG_NAME"] = config_resource_name
    replacements["MODEL_NAME"] = model_resource_name

    model_reference, model_spec, model_resource = create_sagemaker_resource(
        resource_plural=cfg.MODEL_RESOURCE_PLURAL,
        resource_name=model_resource_name,
        spec_file="xgboost_model",
        replacements=replacements,
    )
    assert model_resource is not None
    assert k8s.get_resource_arn(model_resource) is not None

    config_reference, config_spec, config_resource = create_sagemaker_resource(
        resource_plural=cfg.ENDPOINT_CONFIG_RESOURCE_PLURAL,
        resource_name=config_resource_name,
        spec_file="endpoint_config_instance_pools",
        replacements=replacements,
    )
    assert config_resource is not None

    yield (config_reference, config_resource)

    k8s.delete_custom_resource(model_reference, cfg.DELETE_WAIT_PERIOD, cfg.DELETE_WAIT_LENGTH)
    assert delete_custom_resource(config_reference, cfg.DELETE_WAIT_PERIOD, cfg.DELETE_WAIT_LENGTH)


@service_marker
@pytest.mark.canary
class TestEndpointConfig:
    def test_create_endpoint_config(self, single_variant_config):
        (reference, resource) = single_variant_config
        assert k8s.get_resource_exists(reference)

        config_name = resource["spec"].get("endpointConfigName", None)
        endpoint_config_desc = get_sagemaker_endpoint_config(config_name)
        endpoint_arn = endpoint_config_desc["EndpointConfigArn"]
        assert k8s.get_resource_arn(resource) == endpoint_arn

        # random sleep before we check for tags to reduce test flakyness
        time.sleep(cfg.TAG_DELAY_SLEEP)
        resource_tags = resource["spec"].get("tags", None)
        assert_tags_in_sync(endpoint_arn, resource_tags)
        # Delete the k8s resource.
        assert delete_custom_resource(reference, cfg.DELETE_WAIT_PERIOD, cfg.DELETE_WAIT_LENGTH)

        assert get_sagemaker_endpoint_config(config_name) is None

    def test_create_endpoint_config_with_instance_pools(self, instance_pools_config):
        (reference, resource) = instance_pools_config
        assert k8s.get_resource_exists(reference)
        assert k8s.wait_on_condition(
            reference, ack_condition.CONDITION_TYPE_RESOURCE_SYNCED, "True", wait_periods=5, period_length=10
        )
        assert k8s.get_resource_condition(reference, ack_condition.CONDITION_TYPE_TERMINAL) is None
        cr = k8s.get_resource(reference)
        assert cr["spec"]["productionVariants"][0]["instancePools"] == [
            {"instanceType": "ml.c5.large", "priority": 1},
            {"instanceType": "ml.m5.large", "priority": 2},
        ]

        config_name = resource["spec"].get("endpointConfigName", None)
        endpoint_config_desc = get_sagemaker_endpoint_config(config_name)
        assert k8s.get_resource_arn(resource) == endpoint_config_desc["EndpointConfigArn"]

        instance_pools = endpoint_config_desc["ProductionVariants"][0]["InstancePools"]
        assert len(instance_pools) == 2
        assert instance_pools[0]["Priority"] == 1
        assert instance_pools[1]["Priority"] == 2

        assert delete_custom_resource(reference, cfg.DELETE_WAIT_PERIOD, cfg.DELETE_WAIT_LENGTH)
        assert get_sagemaker_endpoint_config(config_name) is None
