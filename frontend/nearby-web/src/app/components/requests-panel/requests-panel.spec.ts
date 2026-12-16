import { ComponentFixture, TestBed } from '@angular/core/testing';
import { RequestsPanel } from './requests-panel';

describe('RequestsPanel', () => {
  let component: RequestsPanel;
  let fixture: ComponentFixture<RequestsPanel>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [RequestsPanel],
    }).compileComponents();

    fixture = TestBed.createComponent(RequestsPanel);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
