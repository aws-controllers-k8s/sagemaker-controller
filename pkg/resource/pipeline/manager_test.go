// Copyright Amazon.com Inc. or its affiliates. All Rights Reserved.
//
// Licensed under the Apache License, Version 2.0 (the "License"). You may
// not use this file except in compliance with the License. A copy of the
// License is located at
//
//     http://aws.amazon.com/apache2.0/
//
// or in the "license" file accompanying this file. This file is distributed
// on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either
// express or implied. See the License for the specific language governing
// permissions and limitations under the License.

package pipeline

import (
	"testing"

	"github.com/aws/aws-sdk-go-v2/aws"

	svcapitypes "github.com/aws-controllers-k8s/sagemaker-controller/apis/v1alpha1"
)

func newPipelineResource(displayName *string) *resource {
	return &resource{ko: &svcapitypes.Pipeline{
		Spec: svcapitypes.PipelineSpec{
			PipelineName:        aws.String("p"),
			PipelineDisplayName: displayName,
		},
	}}
}

func TestLateInitializeFromReadOneOutput_PipelineDisplayName(t *testing.T) {
	rm := &resourceManager{}
	observed := newPipelineResource(aws.String("p"))

	latest := newPipelineResource(nil)
	if rm.incompleteLateInitialization(latest) {
		t.Fatalf("incompleteLateInitialization returned true for unset PipelineDisplayName")
	}
	got := rm.concreteResource(rm.lateInitializeFromReadOneOutput(observed, latest))
	if got.ko.Spec.PipelineDisplayName == nil || *got.ko.Spec.PipelineDisplayName != "p" {
		t.Fatalf("expected PipelineDisplayName %q, got %v", "p", got.ko.Spec.PipelineDisplayName)
	}
	if newResourceDelta(got, observed).DifferentAt("Spec.PipelineDisplayName") {
		t.Fatalf("expected no Spec.PipelineDisplayName delta after late initialization")
	}

	userSet := newPipelineResource(aws.String("user-set"))
	got = rm.concreteResource(rm.lateInitializeFromReadOneOutput(observed, userSet))
	if got.ko.Spec.PipelineDisplayName == nil || *got.ko.Spec.PipelineDisplayName != "user-set" {
		t.Fatalf("expected PipelineDisplayName %q, got %v", "user-set", got.ko.Spec.PipelineDisplayName)
	}
}
